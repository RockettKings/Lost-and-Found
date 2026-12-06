"""Tests for admin ban/unban actions and site-wide ban restrictions"""

from datetime import date
import pytest

from app.models import Item, Report, User

TEST_PASSWORD = "moderation test password"

def _create_user(test_db, email, username, *, is_admin=False, is_banned=False):
    user = User(email=email, username=username, is_admin=is_admin, is_banned=is_banned)
    user.set_password(TEST_PASSWORD)
    test_db.session.add(user)
    test_db.session.commit()
    return user.id

def _create_item(test_db, user_id):
    item = Item(user_id=user_id, title="Backpack", description="Placeholder",
                category="bags", listing_type="lost", general_location="Library", date_reported=date(2026, 12, 1))
    test_db.session.add(item)
    test_db.session.commit()
    return item.id

def _login(client, email):
    response = client.post("/auth/login", data={"identifier": email, "password": TEST_PASSWORD})
    assert response.status_code == 302

def test_ban_page_redirected(client, test_db):
    target_id = _create_user(test_db, "target@example.edu", "Target")
    response = client.post(f"/admin/users/{target_id}/ban")
    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]
    assert test_db.session.get(User, target_id).is_banned is False

def test_unauthorized_cannot_ban_or_unban(client, test_db):
    _create_user(test_db, "student@example.edu", "Student")
    target_id = _create_user(test_db, "target@example.edu", "Target", is_banned=True)
    _login(client, "student@example.edu")

    ban_response = client.post(f"/admin/users/{target_id}/ban")
    unban_response = client.post(f"/admin/users/{target_id}/unban")
    assert ban_response.status_code == 403
    assert unban_response.status_code == 403
    assert test_db.session.get(User, target_id).is_banned is True

def test_ban_user(client, test_db):
    admin_id = _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    target_id = _create_user(test_db, "target@example.edu", "Target")
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/users/{target_id}/ban")
    assert response.status_code == 302
    test_db.session.expire_all()
    assert test_db.session.get(User, target_id).is_banned is True
    assert test_db.session.get(User, admin_id).is_admin is True

def test_attempt_banning_already_banned_user(client, test_db):
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    target_id = _create_user(test_db, "target@example.edu", "Target")
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/users/{target_id}/ban")
    assert response.status_code == 302
    test_db.session.expire_all()
    assert test_db.session.get(User, target_id).is_banned is True
    assert response.headers["Location"].endswith("/admin/reports/")

def test_cannot_ban_admin(client, test_db):
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    target_admin_id = _create_user(test_db, "target-admin@example.edu", "TargetAdmin", is_admin=True)
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/users/{target_admin_id}/ban")
    assert response.status_code == 403
    assert test_db.session.get(User, target_admin_id).is_banned is False

def test_unban_user(client, test_db):
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    target_id = _create_user(test_db, "target@example.edu", "Target", is_banned=True)
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/users/{target_id}/unban")
    assert response.status_code == 302
    test_db.session.expire_all()
    assert test_db.session.get(User, target_id).is_banned is False

def test_attempt_unban_unbanned_user(client, test_db):
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    target_id = _create_user(test_db, "target@example.edu", "Target")
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/users/{target_id}/unban")
    assert response.status_code == 302
    assert test_db.session.get(User, target_id).is_banned is False

@pytest.mark.parametrize("action", ["ban", "unban"])
def test_ban_routes_return_404_for_unknown_user(client, test_db, action):
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/users/9999/{action}")
    assert response.status_code == 404

def test_banned_user_can_read_cannot_submit_reports(client, test_db):
    _create_user(test_db, "banned@example.edu", "Banned", is_banned=True)
    target_id = _create_user(test_db, "target@example.edu", "Target")
    _login(client, "banned@example.edu")

    read_response = client.get("/api/posts/")
    write_response = client.post(f"/api/reports/users/{target_id}", json={"reason": "spam"})
    assert read_response.status_code == 200
    assert write_response.status_code == 403
    assert test_db.session.query(Report).count() == 0

def test_banned_admin_account_unaffected(client, test_db):
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True, is_banned=True)
    target_id = _create_user(test_db, "target@example.edu", "Target")
    _login(client, "admin@example.edu")

    response = client.post(f"/api/reports/users/{target_id}", json={"reason": "spam"})
    assert response.status_code == 201
    assert test_db.session.query(Report).count() == 1

def test_banned_user_can_log_out(client, test_db):
    _create_user(test_db, "banned@example.edu", "Banned", is_banned=True)
    _login(client, "banned@example.edu")

    response = client.post("/auth/logout")
    assert response.status_code == 302
    assert client.get("/api/posts/").status_code == 401