"""Rate limiting (global and per route, Req 29a), and auto-closing posts after 60 days (Req 46)."""

from datetime import timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models import Claim, Item, Notification, utc_now
from app.posts.expiry import close_expired_posts
from tests.test_auth import register
from tests.test_posts import _create_item, _create_user, _login, _valid_post_data


@pytest.fixture
def app_config():
    """conftest's app, but with rate limiting on (each test gets fresh counters)."""
    return {"RATELIMIT_ENABLED": True}


@pytest.fixture
def limited_client(client):
    return client


# RATE LIMITING
# -------------

def test_login_is_limited_after_five_attempts(limited_client):
    for _ in range(5):
        response = limited_client.post("/auth/login", data={"identifier": "x@example.edu", "password": "wrong"})
        assert response.status_code == 200

    response = limited_client.post("/auth/login", data={"identifier": "x@example.edu", "password": "wrong"})

    assert response.status_code == 429
    assert b"Too many requests" in response.data
    assert b"Log in" in response.data  # Rendered inside the normal site layout.


def test_viewing_the_login_page_is_not_limited(limited_client):
    for _ in range(10):
        assert limited_client.get("/auth/login").status_code == 200


def test_register_is_limited(limited_client):
    statuses = [register(limited_client, password="short").status_code for _ in range(6)]
    assert statuses == [200] * 5 + [429]


def test_post_creation_is_limited_with_json_error(limited_client, test_db):
    _create_user(test_db, "student@example.edu")
    _login(limited_client, "student@example.edu")

    statuses = [limited_client.post("/api/posts/", data=_valid_post_data()).status_code
                for _ in range(11)]

    assert statuses == [201] * 10 + [429]
    response = limited_client.post("/api/posts/", data=_valid_post_data())
    assert response.get_json() == {"error": "Too many requests. Please wait a minute and try again."}


def test_production_limits_each_client_ip_separately(tmp_path):
    """Behind Render's proxy, limits must follow the real client IP, not the proxy's."""
    from flask_migrate import upgrade
    from tests.conftest import MIGRATIONS

    app = create_app({
        "APP_ENV": "production", "SECRET_KEY": "x" * 40,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'prod.sqlite3'}",
        "WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": True,
    })
    with app.app_context():
        upgrade(directory=MIGRATIONS)
    client = app.test_client()

    def attempt(ip):
        return client.post("/auth/login", data={"identifier": "x@example.edu", "password": "wrong"},
                           headers={"X-Forwarded-For": ip}).status_code

    try:
        assert [attempt("203.0.113.1") for _ in range(6)][-1] == 429
        assert attempt("203.0.113.2") == 200  # A different visitor is unaffected.
    finally:
        with app.app_context():
            db.engine.dispose()



# GLOBAL RATE LIMIT (29a)
# -----------------------

GLOBAL_PER_MINUTE = 200


def _hit(client, url, times):
    return [client.get(url).status_code for _ in range(times)]


def test_every_route_shares_one_global_limit(limited_client, test_db):
    """Routes without their own limit still count toward one site-wide allowance."""
    _create_user(test_db, "student@example.edu")
    _login(limited_client, "student@example.edu")

    statuses = _hit(limited_client, "/api/posts/", GLOBAL_PER_MINUTE + 1)

    assert statuses[:-1] == [200] * GLOBAL_PER_MINUTE
    assert statuses[-1] == 429
    # A different page shares the same allowance and shows the friendly page.
    page = limited_client.get("/")
    assert page.status_code == 429
    assert b"Too many requests" in page.data


def test_global_limit_counts_each_account_separately(app):
    """Two students behind the same campus IP don't use up each other's limit."""
    # Not the test_db fixture: it holds one app context open for the whole test, and
    # Flask-Login caches the user on it, so two clients would look like one account.
    with app.app_context():
        _create_user(db, "first@example.edu")
        _create_user(db, "second@example.edu")
    first, second = app.test_client(), app.test_client()
    _login(first, "first@example.edu")
    _login(second, "second@example.edu")

    assert _hit(first, "/api/posts/", GLOBAL_PER_MINUTE + 1)[-1] == 429
    assert second.get("/api/posts/").status_code == 200


def test_health_check_and_static_files_are_never_limited(limited_client):
    assert set(_hit(limited_client, "/healthz", GLOBAL_PER_MINUTE + 20)) == {200}
    assert set(_hit(limited_client, "/static/style.css", GLOBAL_PER_MINUTE + 20)) == {200}


def test_logged_out_visitors_are_limited_by_ip(limited_client):
    assert _hit(limited_client, "/auth/register", GLOBAL_PER_MINUTE + 1)[-1] == 429


# AUTO-CLOSING
# ------------

def _age_post(test_db, post_id, days):
    item = test_db.session.get(Item, post_id)
    item.created_at = utc_now() - timedelta(days=days)
    test_db.session.commit()


def test_posts_older_than_60_days_are_closed(test_db):
    user_id = _create_user(test_db, "student@example.edu")
    old, recent, already = (_create_item(test_db, user_id, title=t) for t in ("old", "recent", "done"))
    _age_post(test_db, old, 61)
    _age_post(test_db, recent, 59)
    _age_post(test_db, already, 90)
    test_db.session.get(Item, already).resolved = True
    test_db.session.commit()

    assert close_expired_posts() == 1

    test_db.session.expire_all()
    assert test_db.session.get(Item, old).resolved is True
    assert test_db.session.get(Item, recent).resolved is False


def test_backdated_date_reported_does_not_close_a_new_post(test_db):
    """Age comes from when the post was created, which the poster can't change."""
    from datetime import date
    user_id = _create_user(test_db, "student@example.edu")
    post_id = _create_item(test_db, user_id, date_reported=date(2020, 1, 1))

    assert close_expired_posts() == 0
    assert test_db.session.get(Item, post_id).resolved is False


def test_visiting_the_site_closes_expired_posts(app, client, test_db):
    user_id = _create_user(test_db, "student@example.edu")
    post_id = _create_item(test_db, user_id)
    _age_post(test_db, post_id, 61)
    _login(client, "student@example.edu")
    app.extensions.pop("post_expiry", None)

    post = client.get(f"/api/posts/{post_id}").get_json()["post"]

    assert post["resolved"] is True


def test_close_old_posts_command(app, test_db):
    user_id = _create_user(test_db, "student@example.edu")
    _age_post(test_db, _create_item(test_db, user_id), 61)

    result = app.test_cli_runner().invoke(args=["close-old-posts"])

    assert result.exit_code == 0
    assert "Closed 1 post(s) older than 60 days." in result.output


def test_auto_closed_posts_are_flagged(test_db):
    user_id = _create_user(test_db, "student@example.edu")
    old = _create_item(test_db, user_id, title="old")
    recent = _create_item(test_db, user_id, title="recent")
    _age_post(test_db, old, 61)

    close_expired_posts()

    test_db.session.expire_all()
    assert test_db.session.get(Item, old).auto_closed is True
    assert test_db.session.get(Item, recent).auto_closed is False


def test_auto_close_denies_pending_claims_and_notifies_claimants(test_db):
    owner_id = _create_user(test_db, "owner@example.edu")
    claimant_id = _create_user(test_db, "claimant@example.edu")
    post_id = _create_item(test_db, owner_id, listing_type="found")
    answers = [{"question": "Colour?", "answer": "Blue"}]
    test_db.session.add(Claim(item_id=post_id, claimant_id=claimant_id, ownership_answers=answers))
    test_db.session.commit()
    _age_post(test_db, post_id, 61)

    close_expired_posts()

    test_db.session.expire_all()
    claim = test_db.session.execute(test_db.select(Claim)).scalar_one()
    assert claim.status == "denied"
    notifications = test_db.session.execute(test_db.select(Notification)).scalars().all()
    assert sorted((n.user_id, n.type) for n in notifications) == [
        (claimant_id, "claim_denied"), (claimant_id, "message")]
    denied = next(n for n in notifications if n.type == "claim_denied")
    assert denied.claim_id == claim.id
    # Req 49: the claimant also reads the decision in their conversation.
    message = next(n for n in notifications if n.type == "message").message
    assert message.is_automated and message.text == "The finder marked this claim as not a match."
    assert (message.sender_id, message.recipient_id, message.item_id) == (owner_id, claimant_id, post_id)


def test_auto_closed_posts_stay_out_of_resolved_history_and_stats(client, test_db):
    user_id = _create_user(test_db, "student@example.edu")
    returned = _create_item(test_db, user_id, title="returned")
    expired = _create_item(test_db, user_id, title="expired")
    test_db.session.get(Item, returned).resolved = True
    test_db.session.commit()
    _age_post(test_db, expired, 61)
    close_expired_posts()
    _login(client, "student@example.edu")

    data = client.get(f"/api/profiles/{user_id}?resolved=true").get_json()

    assert [post["title"] for post in data["posts"]] == ["returned"]
    assert data["profile"]["stats"]["total_resolved"] == 1
    assert data["profile"]["stats"]["total_posts"] == 2


def test_owner_can_mark_an_auto_closed_post_as_returned(client, test_db):
    user_id = _create_user(test_db, "student@example.edu")
    post_id = _create_item(test_db, user_id)
    _age_post(test_db, post_id, 61)
    close_expired_posts()
    _login(client, "student@example.edu")
    assert client.get(f"/api/posts/{post_id}").get_json()["post"]["auto_closed"] is True

    response = client.patch(f"/api/posts/{post_id}", json={"resolved": True})

    assert response.status_code == 200
    post = response.get_json()["post"]
    assert (post["resolved"], post["auto_closed"]) == (True, False)
