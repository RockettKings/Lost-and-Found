"""Req 35: admins review open reports, dismiss them, or delete the reported post."""

from datetime import timedelta

from app.models import Item, Report, User, utc_now
from tests.test_auth import login
from tests.test_pages import _account, _item


def _admin(client, app, email="reviewer@example.edu"):
    user_id = _account(client, app, email)
    with app.app_context():
        from app.extensions import db
        db.session.get(User, user_id).is_admin = True
        db.session.commit()
    client.post("/auth/logout")
    return user_id


def _report(test_db, reporter_id, **overrides):
    fields = {
        "reporter_id": reporter_id,
        "reason": "spam",
        "created_at": utc_now(),
    }
    fields.update(overrides)
    report = Report(**fields)
    test_db.session.add(report)
    test_db.session.commit()
    return report


def test_signed_out_visitor_is_sent_to_login(client):
    response = client.get("/admin/reports/")
    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_non_admin_is_refused_and_sees_no_nav_link(client, app):
    _account(client, app, "student@example.edu")
    response = client.get("/admin/reports/")
    assert response.status_code == 403
    home = client.get("/")
    assert b"Reports" not in home.data


def test_admin_sees_open_reports_newest_first(client, app, test_db):
    admin_id = _admin(client, app)
    reporter_id = _account(client, app, "reporter@example.edu")
    client.post("/auth/logout")
    login(client, email="reviewer@example.edu")

    older = _item(test_db, reporter_id, title="Older backpack")
    newer = _item(test_db, reporter_id, title="Newer backpack")
    _report(
        test_db, reporter_id, target_item_id=older.id, reason="duplicate",
        details="Posted twice", created_at=utc_now() - timedelta(hours=2),
    )
    _report(
        test_db, reporter_id, target_item_id=newer.id, reason="inappropriate",
        details="Not a real item", created_at=utc_now(),
    )
    _report(
        test_db, reporter_id, target_item_id=older.id, reason="spam",
        details="Already reviewed", status="dismissed",
    )

    page = client.get("/admin/reports/")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert html.find("Newer backpack") < html.find("Older backpack")
    assert "Inappropriate content" in html
    assert "Duplicate listing" in html
    assert "@reporter" in html
    assert "Not a real item" in html
    assert "Already reviewed" not in html
    assert f'href="/admin/reports/"' in client.get("/").get_data(as_text=True)
    assert admin_id


def test_admin_can_dismiss_a_report(client, app, test_db):
    admin_id = _admin(client, app)
    reporter_id = _account(client, app, "reporter@example.edu")
    client.post("/auth/logout")
    login(client, email="reviewer@example.edu")
    item = _item(test_db, reporter_id)
    report = _report(test_db, reporter_id, target_item_id=item.id, reason="other", details="Looks fine")

    response = client.post(f"/admin/reports/{report.id}/dismiss", follow_redirects=True)
    assert response.status_code == 200
    assert b"Report dismissed." in response.data
    assert b"Looks fine" not in response.data

    test_db.session.expire_all()
    saved = test_db.session.get(Report, report.id)
    assert saved.status == "dismissed"
    assert saved.reviewer_id == admin_id
    assert saved.reviewed_at is not None
    assert test_db.session.get(Item, item.id) is not None


def test_admin_can_delete_a_reported_post(client, app, test_db):
    _admin(client, app)
    reporter_id = _account(client, app, "reporter@example.edu")
    client.post("/auth/logout")
    login(client, email="reviewer@example.edu")
    item = _item(test_db, reporter_id, title="Invalid listing")
    report = _report(test_db, reporter_id, target_item_id=item.id, reason="invalid")

    response = client.post(f"/admin/reports/{report.id}/delete-post", follow_redirects=True)
    assert response.status_code == 200
    assert b"Post deleted and associated reports closed." in response.data
    assert b"Invalid listing" not in response.data

    test_db.session.expire_all()
    assert test_db.session.get(Item, item.id) is None
    assert test_db.session.get(Report, report.id).status == "actioned"


def test_admin_can_ban_from_a_user_report(client, app, test_db):
    _admin(client, app)
    reporter_id = _account(client, app, "reporter@example.edu")
    client.post("/auth/logout")
    target_id = _account(client, app, "target@example.edu")
    client.post("/auth/logout")
    login(client, email="reviewer@example.edu")
    report = _report(
        test_db, reporter_id, target_user_id=target_id, reason="harassment",
        details="Abusive messages",
    )

    page = client.get("/admin/reports/")
    assert b"@target" in page.data
    assert b"Harassment or abusive behavior" in page.data
    assert b"Ban user" in page.data

    response = client.post(f"/admin/reports/{report.id}/ban-user", follow_redirects=True)
    assert b"User banned and report closed." in response.data
    assert b"Abusive messages" not in response.data

    test_db.session.expire_all()
    assert test_db.session.get(User, target_id).is_banned is True
    assert test_db.session.get(Report, report.id).status == "actioned"
    assert b"@target" in client.get("/admin/reports/").data
    assert b"Unban" in client.get("/admin/reports/").data
