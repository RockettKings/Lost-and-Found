"""Req 45: exercise the claim workflow through the app's pages and APIs.

Since Reqs 47-49 the claim starts from the post's contact button and the first message."""

import re
from datetime import date

import pytest

from app.extensions import db
from app.models import Claim, Item, Message


TITLE = "Found blue backpack"
QUESTION = "What is inside the front pocket?"
ANSWER = "A calculator with a zebra sticker"
PICKUP_NOTE = "Meet me by the front desk."
POST_LIMIT = 2


@pytest.fixture
def app_config():
    return {
        "WTF_CSRF_ENABLED": True,
        "RATELIMIT_ENABLED": True,
        "RATELIMIT_STORAGE_URI": "memory://",
        "POST_CREATE_RATE_LIMIT": f"{POST_LIMIT} per minute",
    }


def page_field(page, pattern):
    assert page.status_code == 200
    match = re.search(pattern, page.get_data(as_text=True))
    assert match is not None, f"Expected a form value matching {pattern}"
    return match.group(1)


def csrf_token(page):
    return page_field(page, r'name="csrf-token" content="([^"]+)"')


def register_user(app, username):
    client = app.test_client()
    password = "claim flow test password"
    response = client.post("/auth/register", data={
        "username": username,
        "email": f"{username}@example.edu",
        "password": password,
        "confirm": password,
        "csrf_token": csrf_token(client.get("/auth/register")),
    })
    assert response.status_code == 302
    return client


@pytest.fixture
def poster(app):
    return register_user(app, "poster")


@pytest.fixture
def claimant(app):
    return register_user(app, "claimant")


@pytest.fixture
def third_user(app):
    return register_user(app, "thirduser")


def create_post(client, title, token):
    return client.post("/api/posts/", headers={"X-CSRFToken": token}, json={
        "title": title,
        "description": "Found by the library entrance.",
        "category": "backpack",
        "listing_type": "found",
        "general_location": "Library",
        "date_reported": date.today().isoformat(),
    })


@pytest.fixture
def found_post(poster):
    token = csrf_token(poster.get("/posts/new"))
    created = create_post(poster, TITLE, token)
    assert created.status_code == 201, created.json
    item_id = created.json["post"]["id"]
    response = poster.post(f"/posts/{item_id}/ownership-questions", data={
        "csrf_token": token,
        "questions-0": QUESTION,
    })
    assert response.status_code == 303
    return item_id


@pytest.mark.parametrize("decision", ["approved", "denied"])
def test_found_post_claim_flow(app, poster, claimant, third_user, found_post, decision):
    """Reqs 45 and 47-49: a claim starts from the contact button and the first message."""
    item_page = f"/posts/{found_post}"
    item_api = f"/api/posts/{found_post}"
    compose = f"/messages/new?item_id={found_post}"
    detail = claimant.get(item_page)
    assert detail.status_code == 200
    assert compose.encode() in detail.data
    assert "This is mine – message the finder".encode() in detail.data
    assert f"{item_page}/claims/new".encode() not in detail.data

    compose_page = claimant.get(compose)
    assert b"Automated message" in compose_page.data
    assert QUESTION.encode() in compose_page.data
    submitted = claimant.post(compose, data={
        "csrf_token": csrf_token(compose_page),
        "text": ANSWER,
    })
    assert submitted.status_code == 302
    pending = claimant.get(submitted.location)
    assert pending.status_code == 200
    assert b"data-claim-status>Pending</strong>" in pending.data
    assert ANSWER.encode() in pending.data and QUESTION.encode() in pending.data

    with app.app_context():
        claim = db.session.scalars(db.select(Claim)).one()
        assert claim.item_id == found_post
        assert claim.claimant.email == "claimant@example.edu"
        assert claim.status == "pending"
        # The answers are the conversation itself (Req 48).
        assert claim.ownership_answers == []
        assert claim.supporting_details is None
        claim_id = claim.id
        opening = db.session.scalars(db.select(Message).order_by(Message.id)).all()
        assert [(m.sender.email, m.is_automated) for m in opening] == [
            ("poster@example.edu", True), ("claimant@example.edu", False)]
        assert QUESTION in opening[0].text and opening[1].text == ANSWER

    thread_url = f"/claims/{claim_id}"
    assert submitted.location == thread_url
    assert claimant.get(compose).location == thread_url
    poster_inbox = poster.get("/messages/")
    assert b"New claim" in poster_inbox.data
    assert poster_inbox.data.count(f'href="{thread_url}"'.encode()) == 1
    assert poster.get("/messages/unread-count").json == {"unread": 1}

    review_url = f"/claims/{claim_id}/review"
    review = poster.get(thread_url)
    assert review_url.encode() in review.data
    assert ANSWER.encode() in review.data
    assert b"Not a match" in review.data
    assert poster.get("/messages/unread-count").json == {"unread": 0}
    outsider_detail = third_user.get(thread_url)
    assert outsider_detail.status_code == 404
    assert third_user.get(f"{thread_url}/updates?after=0").status_code == 404
    outsider_token = csrf_token(third_user.get(item_page))
    assert third_user.post(review_url, data={
        "csrf_token": outsider_token, "decision": decision,
    }).status_code == 403

    second_page = third_user.get(compose)
    second_claim = third_user.post(compose, data={
        "csrf_token": csrf_token(second_page),
        "text": "A second claimant's private answer",
    })
    assert second_claim.status_code == 302 and second_claim.location != thread_url
    assert thread_url.encode() not in third_user.get("/messages/").data
    assert claimant.get(second_claim.location).status_code == 404
    assert b"second claimant" not in poster.get(thread_url).data

    sent = claimant.post(thread_url, data={
        "csrf_token": csrf_token(pending),
        "text": "Can we meet at the library to discuss my claim?",
    })
    assert sent.status_code == 302 and sent.location == thread_url
    assert b"Can we meet at the library" in poster.get(thread_url).data

    reviewed = poster.post(review_url, data={
        "csrf_token": csrf_token(review), "decision": decision, "note": PICKUP_NOTE,
    })
    assert reviewed.status_code == 303 and reviewed.location == thread_url
    assert poster.post(review_url, data={
        "csrf_token": csrf_token(review), "decision": decision, "note": PICKUP_NOTE,
    }).status_code == 409
    # Req 49: the decision message, plus the pickup note when approved.
    assert claimant.get("/messages/unread-count").json == {"unread": 1 + int(decision == "approved")}
    label = "Approved" if decision == "approved" else "Not a match"
    decision_text = ("Your claim was approved." if decision == "approved"
                     else "The finder marked this claim as not a match.")
    cursor = page_field(pending, r'data-cursor="(\d+)"')
    updates = claimant.get(f"{thread_url}/updates?after={cursor}").json
    assert updates["claim_status"] == label
    assert decision_text in updates["html"]
    assert (PICKUP_NOTE in updates["html"]) == (decision == "approved")
    assert updates["unread"] == 0
    result = claimant.get(submitted.location)
    assert result.status_code == 200
    assert f"data-claim-status>{label}</strong>".encode() in result.data
    with app.app_context():
        assert db.session.get(Claim, claim_id).status == decision

    reply = poster.post(thread_url, data={
        "csrf_token": csrf_token(review),
        "text": "Thanks for following up.",
    })
    assert reply.status_code == 302
    assert reply.location.encode() in claimant.get("/messages/").data
    assert b"Thanks for following up." in claimant.get(reply.location).data
    assert b"Thanks for following up." not in third_user.get(second_claim.location).data
    with app.app_context():
        messages = db.session.scalars(
            db.select(Message).order_by(Message.id)
        ).all()
        assert all(message.item_id == found_post for message in messages)
        pair = {"poster@example.edu", "claimant@example.edu"}
        thread = [message for message in messages
                  if {message.sender.email, message.recipient.email} == pair]
        assert sum(message.text == PICKUP_NOTE for message in thread) == int(decision == "approved")
        expected = [("poster", True), ("claimant", False), ("claimant", False), ("poster", True)]
        expected += [("poster", False)] * (1 + int(decision == "approved"))
        assert [(message.sender.email.split("@")[0], message.is_automated) for message in thread] == expected

    for non_owner in (claimant, third_user):
        headers = {"X-CSRFToken": csrf_token(non_owner.get(item_page))}
        assert non_owner.get(f"{item_page}/edit").status_code == 403
        assert non_owner.patch(
            item_api, headers=headers, json={"title": "Unauthorized edit"},
        ).status_code == 403
        assert non_owner.delete(item_api, headers=headers).status_code == 403
        assert poster.get(item_api).json["post"]["title"] == TITLE

    headers = {"X-CSRFToken": csrf_token(poster.get(f"{item_page}/edit"))}
    edited = poster.patch(item_api, headers=headers, json={"title": "Found navy backpack"})
    assert edited.status_code == 200
    assert claimant.get(item_api).json["post"]["title"] == "Found navy backpack"
    assert poster.delete(item_api, headers=headers).status_code == 204
    assert claimant.get(item_page).status_code == 404
    with app.app_context():
        assert db.session.get(Item, found_post) is None


def test_post_one_past_configured_limit_is_not_saved(app, poster, found_post):
    # The found-post fixture used the first slot in the two-post allowance.
    token = csrf_token(poster.get("/posts/new"))
    last_allowed = create_post(poster, "Last allowed post", token)
    assert last_allowed.status_code == 201
    blocked = create_post(poster, "Post over the limit", token)
    assert blocked.status_code == 429
    assert "Too many requests" in blocked.json["error"]

    with app.app_context():
        posts = db.session.scalars(db.select(Item).order_by(Item.id)).all()
        assert [(post.id, post.title) for post in posts] == [
            (found_post, TITLE),
            (last_allowed.json["post"]["id"], "Last allowed post"),
        ]
