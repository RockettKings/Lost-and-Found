"""Req 45: exercise the claim workflow through the app's pages and APIs."""

import re
from datetime import date

import pytest

from app.extensions import db
from app.models import Claim, Item, Message


TITLE = "Found blue backpack"
QUESTION = "What is inside the front pocket?"
ANSWER = "A calculator with a zebra sticker"
DETAILS = "I left the backpack at the library after class."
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
    item_page = f"/posts/{found_post}"
    item_api = f"/api/posts/{found_post}"
    claim_form = f"{item_page}/claims/new"
    detail = claimant.get(item_page)
    assert detail.status_code == 200
    assert claim_form.encode() in detail.data

    page = claimant.get(claim_form)
    assert QUESTION.encode() in page.data
    version = page_field(page, r'name="questions_version"[^>]*value="([^"]+)"')
    submitted = claimant.post(claim_form, data={
        "csrf_token": csrf_token(page),
        "questions_version": version,
        "answers-0": ANSWER,
        "supporting_details": DETAILS,
    })
    assert submitted.status_code == 303
    assert submitted.location == "/claims/mine"
    pending = claimant.get(submitted.location)
    assert pending.status_code == 200
    assert b"Status: <strong>Pending</strong>" in pending.data

    with app.app_context():
        claim = db.session.scalars(db.select(Claim)).one()
        assert claim.item_id == found_post
        assert claim.claimant.email == "claimant@example.edu"
        assert claim.status == "pending"
        assert claim.ownership_answers == [{"question": QUESTION, "answer": ANSWER}]
        assert claim.supporting_details == DETAILS
        claim_id = claim.id

    review_url = f"/claims/{claim_id}/review"
    review = poster.get(f"{item_page}/claims")
    assert review_url.encode() in review.data
    assert ANSWER.encode() in review.data
    outsider_detail = third_user.get(f"/claims/{claim_id}")
    assert outsider_detail.status_code == 404
    outsider_token = csrf_token(third_user.get(item_page))
    assert third_user.post(review_url, data={
        "csrf_token": outsider_token, "decision": decision,
    }).status_code == 403
    reviewed = poster.post(review_url, data={
        "csrf_token": csrf_token(review), "decision": decision,
    })
    assert reviewed.status_code == 303
    result = claimant.get(submitted.location)
    assert result.status_code == 200
    assert f"Status: <strong>{decision.capitalize()}</strong>".encode() in result.data
    with app.app_context():
        assert db.session.get(Claim, claim_id).status == decision

    compose = f"/messages/new?item_id={found_post}"
    assert compose.encode() in detail.data
    sent = claimant.post(compose, data={
        "csrf_token": csrf_token(claimant.get(compose)),
        "text": "Can we meet at the library to discuss my claim?",
    })
    assert sent.status_code == 302
    assert sent.location.encode() in poster.get("/messages/").data
    message = poster.get(sent.location)
    assert b"Can we meet at the library to discuss my claim?" in message.data
    reply = poster.post(sent.location, data={
        "csrf_token": csrf_token(message),
        "text": "Meet me by the front desk.",
    })
    assert reply.status_code == 302
    assert reply.location.encode() in claimant.get("/messages/").data
    assert b"Meet me by the front desk." in claimant.get(reply.location).data
    for message_url in (sent.location, reply.location):
        assert third_user.get(message_url).status_code == 404
    with app.app_context():
        messages = db.session.scalars(
            db.select(Message).order_by(Message.id)
        ).all()
        assert [message.item_id for message in messages] == [found_post, found_post]
        assert [(message.sender.email, message.recipient.email) for message in messages] == [
            ("claimant@example.edu", "poster@example.edu"),
            ("poster@example.edu", "claimant@example.edu"),
        ]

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
