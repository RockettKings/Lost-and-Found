import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Item, Message, User

PASSWORD = "private messaging test password"


@pytest.fixture
def participants(app):
    password_hash = generate_password_hash(PASSWORD)
    users = [User(email=f"{name}@example.edu", password_hash=password_hash)
             for name in ("sender", "recipient", "outsider")]
    # A lost post, so the first message is plain messaging; found-post claims are in
    # test_claim_flow.py and test_message_claim_flow.py.
    post = Item(user=users[1], title="Backpack", description="Blue backpack",
                category="bags", listing_type="lost", general_location="Library")
    with app.app_context():
        db.session.add_all([*users, post])
        db.session.commit()
        return (*[user.id for user in users], post.id)


def sign_in(client, name):
    response = client.post("/auth/login", data={
        "identifier": f"{name}@example.edu", "password": PASSWORD,
    })
    assert response.status_code == 302


@pytest.mark.parametrize("entry_point", ["profile", "post"])
def test_message_from_entry_point_and_immediate_reply(app, participants, entry_point):
    sender_id, recipient_id, _outsider_id, post_id = participants
    sender = app.test_client()
    recipient = app.test_client()
    sign_in(sender, "sender")
    sign_in(recipient, "recipient")

    if entry_point == "post":
        page, compose, item_id = f"/posts/{post_id}", f"/messages/new?item_id={post_id}", post_id
    else:
        page, compose, item_id = f"/profiles/{recipient_id}", f"/messages/new?to={recipient_id}", None

    assert compose.encode() in sender.get(page).data
    assert sender.get(compose).status_code == 200
    sent = sender.post(compose, data={"text": "Is this yours?", "sender_id": recipient_id})
    assert sent.status_code == 302
    inbox = recipient.get("/messages/")
    assert sent.location.encode() in inbox.data
    assert b'aria-label="Messages, 1 unread message"' in inbox.data
    assert recipient.get("/messages/unread-count").json == {"unread": 1}
    opened = recipient.get(sent.location)
    assert b"Is this yours?" in opened.data
    assert b"Reply" in opened.data
    assert recipient.get("/messages/unread-count").json == {"unread": 0}
    first_message_id = sent.location.rsplit("/", 1)[-1]
    thread_page = sender.get(sent.location)
    assert f'data-updates-url="{sent.location}/updates"'.encode() in thread_page.data
    assert f'data-cursor="{first_message_id}"'.encode() in thread_page.data
    updates_url = f"{sent.location}/updates?after={first_message_id}"
    assert sender.get(updates_url).json["html"] == ""

    reply = recipient.post(sent.location, data={"text": "Yes, thank you!"})
    assert reply.status_code == 302
    assert sender.get("/messages/unread-count").json == {"unread": 1}
    updates = sender.get(updates_url)
    assert updates.cache_control.no_store
    assert 'class="bubble theirs"' in updates.json["html"]
    assert "Yes, thank you!" in updates.json["html"]
    assert "Is this yours?" not in updates.json["html"]
    assert updates.json["unread"] == 0
    cursor = updates.json["cursor"]
    assert sender.get(f"{sent.location}/updates?after={cursor}").json["html"] == ""
    with app.app_context():
        messages = db.session.scalars(db.select(Message).order_by(Message.id)).all()
        people = [(m.sender_id, m.recipient_id, m.item_id, m.text) for m in messages
                  if not m.is_automated]
        assert people == [
            (sender_id, recipient_id, item_id, "Is this yours?"),
            (recipient_id, sender_id, item_id, "Yes, thank you!"),
        ]
        # Req 48: only a conversation about a post opens with an automated prompt.
        automated = [(m.sender_id, m.recipient_id, m.id < messages[-2].id)
                     for m in messages if m.is_automated]
        assert automated == ([(recipient_id, sender_id, True)] if entry_point == "post" else [])
        assert all(message.sent_at is not None for message in messages)


def test_message_rejects_outsiders_and_blank_body(app, participants):
    _, recipient_id, _, _ = participants
    sender = app.test_client()
    outsider = app.test_client()
    anonymous = app.test_client()
    sign_in(sender, "sender")
    sign_in(outsider, "outsider")
    compose = f"/messages/new?to={recipient_id}"

    invalid = sender.post(compose, data={"text": "  "})
    assert b"This field is required." in invalid.data
    with app.app_context():
        assert db.session.scalars(db.select(Message)).first() is None

    sent = sender.post(compose, data={"text": "Private message"})
    assert sent.status_code == 302
    assert sent.location.encode() not in outsider.get("/messages/").data
    assert outsider.get(sent.location).status_code == 404
    assert outsider.post(sent.location, data={"text": "Unauthorized reply"}).status_code == 404
    assert anonymous.get(sent.location).status_code == 302
    assert outsider.get(f"{sent.location}/updates?after=0").status_code == 404
    assert anonymous.get(f"{sent.location}/updates?after=0").status_code == 302
    with app.app_context():
        assert len(db.session.scalars(db.select(Message)).all()) == 1
