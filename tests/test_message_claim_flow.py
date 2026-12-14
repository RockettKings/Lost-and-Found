# ============================================================================
# Prologue
# Name:          tests/test_message_claim_flow.py
# Description:   Tests for Reqs 47-51: one contact button per post, the
#                automated first message, claims started from it, and the
#                automatic ownership questions.
# Inputs:        pytest fixtures (app) and test users made in the file.
# Outputs:       Pass/fail results.
# Errors/notes:  None beyond failing assertions. Runs on the separate test
#                database.
# Collaborators: None
# Author:        Jaycob Campos
# Created:       2026-12-06
# Revised:       None
# ============================================================================
"""Reqs 47-49: one contact button, an automated first message, and claims started from it."""

import pytest
from flask_migrate import downgrade, upgrade
from sqlalchemy import text
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Claim, Item, Message, Notification, User
from tests.conftest import MIGRATIONS

PASSWORD = "message claim flow test password"
QUESTIONS = ["What color is the keychain?", "What is written inside?"]


@pytest.fixture
def people(app):
    password_hash = generate_password_hash(PASSWORD)
    users = [User(email=f"{name}@example.edu", username=name, password_hash=password_hash)
             for name in ("poster", "visitor", "other")]
    posts = {
        "found": Item(user=users[0], title="Black wallet", description="Found in Budig",
                      category="wallet", listing_type="found", general_location="Budig Hall",
                      ownership_questions=QUESTIONS),
        "found_plain": Item(user=users[0], title="Silver bottle", description="By the gym",
                            category="water_bottle", listing_type="found", general_location="Gym"),
        "resolved": Item(user=users[0], title="Red umbrella", description="Returned already",
                         category="umbrella", listing_type="found", general_location="Union",
                         resolved=True),
        "lost": Item(user=users[0], title="Blue headphones", description="Lost near Wescoe",
                     category="headphones", listing_type="lost", general_location="Wescoe"),
    }
    with app.app_context():
        db.session.add_all([*users, *posts.values()])
        db.session.commit()
        ids = {name: user.id for name, user in zip(("poster", "visitor", "other"), users)}
        ids.update({name: post.id for name, post in posts.items()})
        return ids


def signed_in(app, name):
    client = app.test_client()
    response = client.post("/auth/login", data={
        "identifier": f"{name}@example.edu", "password": PASSWORD,
    })
    assert response.status_code == 302
    return client


@pytest.mark.parametrize("post, label", [
    ("found", "This is mine – message the finder"),
    ("found_plain", "This is mine – message the finder"),
    ("resolved", "Message the finder"),
    ("lost", "I found this – message the owner"),
])
def test_one_contact_button_worded_for_the_post(app, people, post, label):
    page = signed_in(app, "visitor").get(f"/posts/{people[post]}").get_data(as_text=True)
    assert f'href="/messages/new?item_id={people[post]}"' in page
    assert f">{label}</a>" in page
    assert page.count("/messages/new?item_id=") == 1
    assert "/claims/new" not in page
    assert "Claim this item" not in page
    assert "has not added ownership questions" not in page


def test_poster_sees_questions_link_and_no_contact_button(app, people):
    poster = signed_in(app, "poster")
    found = poster.get(f"/posts/{people['found']}").get_data(as_text=True)
    assert f'/posts/{people["found"]}/ownership-questions' in found
    assert "/messages/new" not in found
    lost = poster.get(f"/posts/{people['lost']}").get_data(as_text=True)
    assert "ownership-questions" not in lost and "/messages/new" not in lost


@pytest.mark.parametrize("post, expected", [
    # Req 51: the category's questions first, then the poster's own.
    ("found", ["To confirm \"Black wallet\" is yours", "1. What name is on the ID inside?",
               "2. What cards are inside, like which bank or a KU ID?",
               "3. What else is in it, like photos, receipts, or tickets?",
               "4. What color is the keychain?", "5. What is written inside?"]),
    ("found_plain", ["1. What was in it?", "2. Is there a name or writing on the bottom or under the lid?",
                     "3. Is anything missing or broken, like the straw or a cap?"]),
    ("lost", ["Tell them where and when you found it"]),
])
def test_composer_shows_the_automated_prompt_first(app, people, post, expected):
    page = signed_in(app, "visitor").get(f"/messages/new?item_id={people[post]}")
    assert page.status_code == 200
    html = page.get_data(as_text=True).replace("&#34;", '"').replace("&#39;", "'")
    assert "Automated message" in html
    for fragment in expected:
        assert fragment in html
    assert html.index("Automated message") < html.index("<textarea")


def test_profile_messages_have_no_prompt(app, people):
    page = signed_in(app, "visitor").get(f"/messages/new?to={people['poster']}")
    assert b"Automated message" not in page.data


def test_first_message_saves_prompt_once_and_starts_a_claim(app, people):
    visitor = signed_in(app, "visitor")
    compose = f"/messages/new?item_id={people['found']}"
    sent = visitor.post(compose, data={"text": "Blue keychain, my name inside"})
    with app.app_context():
        claim = db.session.scalars(db.select(Claim)).one()
        assert sent.status_code == 302 and sent.location == f"/claims/{claim.id}"
        assert (claim.item_id, claim.claimant_id, claim.status) == (people["found"], people["visitor"], "pending")
        assert claim.ownership_answers == []
        messages = db.session.scalars(db.select(Message).order_by(Message.id)).all()
        assert [(m.sender_id, m.recipient_id, m.is_automated) for m in messages] == [
            (people["poster"], people["visitor"], True),
            (people["visitor"], people["poster"], False),
        ]
        assert messages[0].sent_at <= messages[1].sent_at
        notifications = db.session.scalars(db.select(Notification)).all()
        # The visitor read the prompt while writing, so it raises no notification.
        assert all(n.user_id == people["poster"] for n in notifications)
        assert sorted(n.type for n in notifications) == ["claim_submitted", "message"]

    page = visitor.get(sent.location).get_data(as_text=True)
    assert 'class="bubble automated"' in page and "Blue keychain" in page

    assert visitor.post(sent.location, data={"text": "When can I pick it up?"}).status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Claim.id))) == 1
        assert db.session.scalar(db.select(db.func.count(Message.id)).where(Message.is_automated)) == 1

    poster_page = signed_in(app, "poster").get(sent.location).get_data(as_text=True)
    assert "Check their answers in the conversation below" in poster_page
    assert ">Not a match</button>" in poster_page


def test_lost_post_first_message_has_prompt_but_no_claim(app, people):
    visitor = signed_in(app, "visitor")
    compose = f"/messages/new?item_id={people['lost']}"
    sent = visitor.post(compose, data={"text": "Found them on a bench"})
    assert sent.status_code == 302 and sent.location.startswith("/messages/")
    assert b"Automated message" not in visitor.get(compose).data  # already talking
    visitor.post(compose, data={"text": "Still have them"})
    with app.app_context():
        assert db.session.scalar(db.select(Claim.id)) is None
        assert db.session.scalar(db.select(db.func.count(Message.id)).where(Message.is_automated)) == 1


@pytest.mark.parametrize("setup", ["resolved", "approved_for_someone_else"])
def test_no_claim_when_the_item_is_not_taking_claims(app, people, setup):
    post = people["resolved"] if setup == "resolved" else people["found"]
    if setup == "approved_for_someone_else":
        with app.app_context():
            db.session.add(Claim(item_id=post, claimant_id=people["other"], ownership_answers=[],
                                 status="approved"))
            db.session.commit()
    sent = signed_in(app, "visitor").post(f"/messages/new?item_id={post}", data={"text": "Hi"})
    assert sent.status_code == 302
    with app.app_context():
        claims = db.session.scalars(db.select(Claim).where(Claim.claimant_id == people["visitor"])).all()
        assert claims == []
        assert db.session.scalar(db.select(db.func.count(Message.id))) == 2


def test_a_pending_claim_from_the_old_form_is_not_duplicated(app, people):
    with app.app_context():
        db.session.add(Claim(item_id=people["found"], claimant_id=people["visitor"],
                             ownership_answers=[{"question": QUESTIONS[0], "answer": "Blue"}]))
        db.session.commit()
    visitor = signed_in(app, "visitor")
    # The composer sends them to their existing claim thread instead.
    assert visitor.get(f"/messages/new?item_id={people['found']}").status_code == 302
    sent = visitor.post(f"/messages/new?item_id={people['found']}", data={"text": "Following up"})
    assert sent.status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Claim.id))) == 1


def test_banned_user_saves_nothing(app, people):
    with app.app_context():
        db.session.get(User, people["visitor"]).is_banned = True
        db.session.commit()
    sent = signed_in(app, "visitor").post(f"/messages/new?item_id={people['found']}",
                                          data={"text": "Mine"})
    assert sent.status_code == 403
    with app.app_context():
        assert db.session.scalar(db.select(Message.id)) is None
        assert db.session.scalar(db.select(Claim.id)) is None


def test_automated_flag_migration_preserves_existing_messages(app, people):
    with app.app_context():
        db.session.remove()
        downgrade(directory=MIGRATIONS, revision="0010")
        db.session.execute(text(
            "INSERT INTO messages (sender_id, recipient_id, text, sent_at) "
            "VALUES (:sender, :recipient, 'Existing message', '2026-12-01 12:00:00')"
        ), {"sender": people["visitor"], "recipient": people["poster"]})
        db.session.commit()
        upgrade(directory=MIGRATIONS)
        message = db.session.scalars(db.select(Message)).one()
        assert message.text == "Existing message" and message.is_automated is False


def test_every_category_has_default_questions():
    from app.categories import POST_CATEGORIES
    from app.claims.default_questions import DEFAULT_QUESTIONS, default_questions_for

    assert set(DEFAULT_QUESTIONS) == POST_CATEGORIES
    # The top three per category from documents/ownership-questions.md.
    assert all(len(questions) == 3 for questions in DEFAULT_QUESTIONS.values())
    assert default_questions_for("not a category") == DEFAULT_QUESTIONS["other"]


def test_poster_page_lists_default_questions_and_extras_are_optional(app, people):
    poster = signed_in(app, "poster")
    path = f"/posts/{people['found_plain']}/ownership-questions"
    page = poster.get(path).get_data(as_text=True)
    assert "What was in it?" in page and "Extra question 1 (optional)" in page
    assert poster.post(path, data={"questions-0": ""}).status_code == 303
    with app.app_context():
        assert db.session.get(Item, people["found_plain"]).ownership_questions == []
