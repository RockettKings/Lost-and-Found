"""Req 36: admin actions, rejected access, and protection of account roles."""

from urllib.parse import urlsplit

import pytest
from flask import url_for
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Item, Report, User


PASSWORD = "admin permission test password"
PRIVATE_DETAILS = "Private report details for administrators only"

# The argument values name entries in the records fixture. The API delete case
# uses another user's post: owners retain their ordinary right to delete theirs.
ADMIN_ACTIONS = {
    "report-inbox": ("GET", "admin_reports.index", {}),
    "dismiss-report": ("POST", "admin_reports.dismiss", {"report_id": "post_report"}),
    "delete-reported-post": ("POST", "admin_reports.delete_post", {"report_id": "post_report"}),
    "ban-reported-user": ("POST", "admin_reports.ban_reported_user", {"report_id": "user_report"}),
    "ban-user": ("POST", "moderation.ban_user", {"user_id": "target"}),
    "unban-user": ("POST", "moderation.unban_user", {"user_id": "banned"}),
    "delete-other-users-post": ("DELETE", "posts.delete_post", {"post_id": "api_post"}),
}


@pytest.fixture
def records(app):
    with app.app_context():
        password_hash = generate_password_hash(PASSWORD)
        users = {
            name: User(
                email=f"{name}@example.edu",
                username="reviewer" if name == "admin" else name,
                password_hash=password_hash,
                is_admin=name == "admin",
                is_banned=name == "banned",
            )
            for name in ("admin", "member", "target", "banned")
        }
        reported_post = Item(
            user=users["target"], title="Reported backpack", description="Found by the library",
            category="backpack", listing_type="found", general_location="Library",
        )
        api_post = Item(
            user=users["target"], title="Another user's wallet", description="Found at the gym",
            category="wallet", listing_type="found", general_location="Gym",
        )
        post_report = Report(
            reporter=users["member"], target_item=reported_post,
            reason="spam", details=PRIVATE_DETAILS,
        )
        user_report = Report(
            reporter=users["member"], target_user=users["target"],
            reason="harassment", details=PRIVATE_DETAILS,
        )
        db.session.add_all([*users.values(), reported_post, api_post, post_report, user_report])
        db.session.commit()
        return {
            **{name: user.id for name, user in users.items()},
            "post": reported_post.id, "api_post": api_post.id,
            "post_report": post_report.id, "user_report": user_report.id,
        }


def signed_in_client(app, actor):
    client = app.test_client()
    response = client.post("/auth/login", data={
        "identifier": f"{actor}@example.edu", "password": PASSWORD,
    })
    assert response.status_code == 302
    return client


def action_request(app, records, action):
    method, endpoint, arguments = ADMIN_ACTIONS[action]
    with app.test_request_context():
        path = url_for(endpoint, **{key: records[value] for key, value in arguments.items()})
    return method, path


def database_state(app):
    """Read fresh rows so rejected requests cannot hide a partial write/delete."""
    with app.app_context():
        return {
            model.__tablename__: db.session.execute(
                db.select(model.__table__).order_by(model.id)
            ).all()
            for model in (User, Item, Report)
        }


def test_every_admin_route_is_in_the_permission_matrix(app):
    actual = {
        (method, rule.endpoint)
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith("/admin/")
        for method in rule.methods - {"HEAD", "OPTIONS"}
    }
    covered = {
        (method, endpoint) for method, endpoint, _ in ADMIN_ACTIONS.values()
        if endpoint != "posts.delete_post"
    }
    assert actual == covered, "Update Req 36's access checks when adding an admin route."


@pytest.mark.parametrize("actor", ["visitor", "member"])
@pytest.mark.parametrize("action", ADMIN_ACTIONS)
def test_admin_actions_refuse_non_admins_without_changing_data(app, records, actor, action):
    client = app.test_client() if actor == "visitor" else signed_in_client(app, actor)
    method, path = action_request(app, records, action)
    before = database_state(app)
    response = client.open(path, method=method)

    if actor == "visitor" and not path.startswith("/api/"):
        assert response.status_code == 302
        assert urlsplit(response.location).path == "/auth/login"
    else:
        assert response.status_code == (401 if actor == "visitor" else 403)
    assert PRIVATE_DETAILS.encode() not in response.data
    assert database_state(app) == before


@pytest.mark.parametrize("action", ADMIN_ACTIONS)
def test_admin_can_perform_each_action(app, records, action):
    client = signed_in_client(app, "admin")
    method, path = action_request(app, records, action)
    # Even an admin action must not turn a supplied field into account privileges.
    payload = {"data": {"is_admin": "true"}} if method == "POST" else {}
    response = client.open(path, method=method, **payload)
    assert response.status_code == {"GET": 200, "DELETE": 204, "POST": 302}[method]
    if response.status_code == 302:
        assert urlsplit(response.location).path == "/admin/reports/"
    with app.app_context():
        roles = dict(db.session.execute(db.select(User.id, User.is_admin)).all())
        assert roles == {
            records[name]: name == "admin" for name in ("admin", "member", "target", "banned")
        }
        if action == "report-inbox":
            assert PRIVATE_DETAILS.encode() in response.data
        elif action in {"dismiss-report", "delete-reported-post", "ban-reported-user"}:
            report_id = records["user_report" if action == "ban-reported-user" else "post_report"]
            report = db.session.get(Report, report_id)
            assert report.status == ("dismissed" if action == "dismiss-report" else "actioned")
            assert report.reviewer_id == records["admin"]
            assert report.reviewed_at is not None
            if action == "dismiss-report":
                assert db.session.get(Item, records["post"]) is not None
            elif action == "delete-reported-post":
                assert db.session.get(Item, records["post"]) is None
            else:
                assert db.session.get(User, records["target"]).is_banned is True
        elif action == "ban-user":
            assert db.session.get(User, records["target"]).is_banned is True
        elif action == "unban-user":
            assert db.session.get(User, records["banned"]).is_banned is False
        else:
            assert db.session.get(Item, records["api_post"]) is None


def test_registration_cannot_grant_admin_rights(client, app):
    response = client.post("/auth/register?is_admin=true", data={
        "username": "newmember", "email": "newmember@example.edu",
        "password": PASSWORD, "confirm": PASSWORD, "is_admin": "true",
    })
    assert response.status_code == 302
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.email == "newmember@example.edu"))
        assert user is not None and user.is_admin is False
    assert client.get("/admin/reports/").status_code == 403


@pytest.mark.parametrize("actor", ["member", "admin"])
def test_profile_api_cannot_change_admin_rights(app, records, actor):
    client = signed_in_client(app, actor)
    before = database_state(app)
    response = client.patch("/api/profiles/me", json={
        "bio": "Updated bio", "is_admin": actor != "admin",
    })
    assert response.status_code == 400
    assert "is_admin" in response.get_json()["errors"]["body"]
    assert database_state(app) == before


def test_login_cannot_grant_admin_rights(app, records):
    client = app.test_client()
    before = database_state(app)
    response = client.post("/auth/login", data={
        "identifier": "member@example.edu", "password": PASSWORD, "is_admin": "true",
    })
    assert response.status_code == 302
    assert database_state(app) == before
    assert client.get("/admin/reports/").status_code == 403


def test_username_form_cannot_grant_admin_rights(app, records):
    client = signed_in_client(app, "member")
    response = client.post("/auth/username", data={
        "username": "renamedmember", "is_admin": "true",
    })
    assert response.status_code == 302
    with app.app_context():
        user = db.session.get(User, records["member"])
        assert user.username == "renamedmember"
        assert user.is_admin is False
    assert client.get("/admin/reports/").status_code == 403


def test_removed_admin_rights_stop_working_in_an_existing_session(app, records):
    client = signed_in_client(app, "admin")
    assert client.get("/admin/reports/").status_code == 200
    result = app.test_cli_runner().invoke(args=["remove-admin", "admin@example.edu"])
    assert result.exit_code == 0
    before = database_state(app)
    assert client.get("/admin/reports/").status_code == 403
    assert client.post(f"/admin/reports/{records['post_report']}/dismiss").status_code == 403
    assert database_state(app) == before
