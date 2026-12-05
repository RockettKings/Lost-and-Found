"""Tests for user reports and admin review workflow"""

from datetime import date
import pytest

from app.models import Item, Report, User

TEST_PASSWORD = "reports test password"

## HELPERS

def _create_user(test_db, email, username, *, is_admin=False, is_banned=False):
    user = User(email=email, username=username, is_admin=is_admin, is_banned=is_banned)
    user.set_password(TEST_PASSWORD)
    test_db.session.add(user)
    test_db.session.commit()
    return user.id

def _create_item(test_db, user_id, *, title="Backpack", photo_key=None):
    item = Item(user_id=user_id, title=title, description="A red backpack", category="bags", 
                listing_type="lost", general_location="library", date_reported=date(2026,12,1), photo_key=photo_key)
    test_db.session.add(item)
    test_db.session.commit()
    return item.id

def _create_report(test_db, reporter_id, *, target_item_id=None, target_user_id=None, reason="spam", details=None, status="open"):
    report = Report(reporter_id=reporter_id, target_item_id=target_item_id, target_user_id=target_user_id,
                    reason=reason, details=details, status=status)
    test_db.session.add(report)
    test_db.session.commit()
    return report.id

def _login(client, email):
    response = client.post("/auth/login", data={"identifier": email, "password": TEST_PASSWORD})
    assert response.status_code == 302

## Submitting reports

def test_report_post_success(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    _login(client, "reporter@example.edu")

    response = client.post(f"/api/reports/posts/{item_id}",
                           json={"reason": "inappropriate", "details": "   Contains prohibited content.   "})
    assert response.status_code == 201
    
    payload = response.get_json()
    assert payload["message"] == "Report submitted successfully."

    report = test_db.session.get(Report, payload["report_id"])
    assert report is not None
    assert report.reporter_id == reporter_id
    assert report.target_item_id == item_id
    assert report.target_user_id is None
    assert report.reason == "inappropriate"
    assert report.details == "Contains prohibited content."
    assert report.status == "open"
    assert report.reviewer_id is None
    assert report.reviewed_at is None

def test_report_user_success(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    target_id = _create_user(test_db, "target@example.edu", "Reporter")
    _login(client, "reporter@example.edu")

    response = client.post(f"/api/reports/users/{target_id}",
                           json={"reason": "harassment", "details": "Repeated abusive messages."})
    assert response.status_code == 201

    report = test_db.session.get(Report, response.get_json()["report_id"])
    assert report.reporter_id == reporter_id
    assert report.target_user_id == target_id
    assert report.target_item_id is None
    assert report.reason == "harassment"
    assert report.details == "Repeated abusive messages."
    assert report.status == "open"

def test_blank_report_details(client, test_db):
    _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    _login(client, "reporter@example.edu")

    response = client.post(f"/api/reports/posts/{item_id}", json={"reason": "spam", "details": "    "})
    assert response.status_code == 201

    report = test_db.session.get(Report, response.get_json()["report_id"])
    assert report.details is None

def test_report_requires_login(client):
    post_response = client.post("/api/reports/posts/1", json={"reason": "spam"})
    user_response = client.post("/api/reports/users/1", json={"reason": "spam"})

    assert post_response.status_code == 401
    assert user_response.status_code == 401

def test_report_post_not_found(client, test_db):
    _create_user(test_db, "reporter@example.edu", "Reporter")
    _login(client, "reporter@example.edu")

    response = client.post("/api/reports/posts/9999", json={"reason": "spam"})
    assert response.status_code == 404
    assert response.get_json()["error"] == "Post not found."

def test_report_user_not_found(client, test_db):
    _create_user(test_db, "reporter@example.edu", "Reporter")
    _login(client, "reporter@example.edu")

    response = client.post("/api/reports/users/9999", json={"reason": "spam"})

    assert response.status_code == 404
    assert response.get_json()["error"] == "User not found."

def test_cannot_report_own_post(client, test_db):
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    _login(client, "owner@example.edu")

    response = client.post(f"/api/reports/posts/{item_id}", json={"reason": "spam"})
    assert response.status_code == 400
    assert response.get_json()["error"] == "You cannot report your own post."
    assert test_db.session.query(Report).count() == 0

def test_cannot_report_self(client, test_db):
    user_id = _create_user(test_db, "student@example.edu", "Student")
    _login(client, "student@example.edu")

    response = client.post(f"/api/reports/users/{user_id}", json={"reason": "spam"})
    assert response.status_code == 400
    assert response.get_json()["error"] == "You cannot report yourself."
    assert test_db.session.query(Report).count() == 0

def test_report_requires_json(client, test_db):
    _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    _login(client, "reporter@example.edu")

    response = client.post(f"/api/reports/posts/{item_id}", data={"reason": "spam"})
    assert response.status_code == 400
    assert response.get_json()["error"] == "Use application/json."

@pytest.mark.parametrize(("payload", "error_key"), [
    ([], "body"),
    ({"details": "Missing reason"}, "reason"),
    ({"reason": "invalid reason"}, "reason"),
    ({"reason": "spam", "unexpected": "field"}, "body")
    ({"reason": "spam", "details": 123}, "details")
    ({"reason": "spam", "details": "x"*501}, "details")
])
def test_invalid_post_payload_rejected(client, test_db, payload, error_key):
    _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    _login(client, "reporter@example.edu")

    response = client.post(f"/api/reports/posts/{item_id}", json=payload)
    assert response.status_code == 400
    assert error_key in response.get_json()["errors"]
    assert test_db.session.query(Report).count() == 0

# Review
def test_user_report_rejects_only_reason(client, test_db):
    _create_user(test_db, "reporter@example.edu", "Reporter")
    target_id = _create_user(test_db, "target@example.edu", "Target")
    _login(client, "reporter@example.edu")

    response = client.post(f"/api/reports/users/{target_id}", json={"reason": "duplicate"})
    assert response.status_code == 400
    assert "reason" in response.get_json()["errors"]
    assert test_db.session.query(Report).count() == 0

def test_duplicate_open_post_report_rejected(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    _login(client, "reporter@example.edu")
    payload = {"reason": "spam"}

    first = client.post(f"/api/reports/posts/{item_id}", json=payload)
    second = client.post(f"/api/reports/posts/{item_id}", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert test_db.session.query(Report).filter_by(reporter_id=reporter_id, target_item_id=item_id, status="open").count() == 1

def test_duplicate_open_user_report_rejected(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    target_id = _create_user(test_db, "target@example.edu", "Target")
    _login(client, "reporter@example.edu")
    payload = {"reason": "spam"}

    first = client.post(f"/api/reports/users/{target_id}", json=payload)
    second = client.post(f"/api/reports/users/{target_id}", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert test_db.session.query(Report).filter_by(reporter_id=reporter_id, target_user_id=target_id, status="open").count() == 1

def test_can_report_again_after_previous_closed(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    _create_report(test_db, reporter_id, target_item_id=item_id, status="dismissed")
    _login(client, "reporter@example.edu")

    response = client.post(f"/api/reports/posts/{item_id}", json={"reason": "spam"})
    assert response.status_code == 201
    assert test_db.session.query(Report).filter_by(reporter_id=reporter_id, target_item_id=item_id).count() == 2

## Admin report queue and reviewing actions

def test_admin_reports_page_redirects_to_login(client):
    response = client.get("/admin/reports/")
    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]

def test_unauthorized_cannot_access_admin_reports_page(client, test_db):
    _create_user(test_db, "student@example.edu", "Student")
    _login(client, "student@example.edu")

    response = client.get("/admin/reports/")
    assert response.status_code == 403

def test_admin_reports_page_display(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    banned_id = _create_user(test_db, "banned@example.edu", "Banned User", is_banned=True)
    item_id = _create_item(test_db, owner_id, title="Laptop")
    _create_report(test_db, reporter_id, target_item_id=item_id, reason="inappropriate", details="Prohibited material.")
    _create_report(test_db, reporter_id, target_user_id=banned_id, reason="harassment", details="Repeated abusive messages.")
    _create_report(test_db, reporter_id, target_item_id=item_id, reason="spam", status="dismissed", details="This closed report should not appear.")
    _login(client, "admin@example.edu")

    response = client.get("/admin/reports/")
    assert response.status_code == 200
    assert b"Laptop" in response.data
    assert b"Prohibited Material." in response.data
    assert b"Repeated abusive messages." in response.data
    assert b"Banned User" in response.data
    assert b"This closed report should not appear" not in response.data

@pytest.mark.parametrize("action", ["dismiss", "delete-post", "ban-user", "ban", "unban"])
def test_unauthorized_admin_actions(client, test_db, action):
    _create_user(test_db, "student@example.edu", "Student")
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    post_report_id = _create_report(test_db, reporter_id=reporter_id, target_item_id=item_id)
    target_id = _create_report(test_db, "target@example.edu", "Target")
    user_report_id = _create_report(test_db, reporter_id=reporter_id, target_user_id=target_id)
    banned_id = _create_user(test_db, "banned@example.edu", "Banned", is_banned=True)
    _login(client, "reporter@example.edu")

    paths = {
        "dismiss": f"/admin/reports/{post_report_id}/dismiss",
        "delete-post": f"admin/reports/{post_report_id}/delete-post",
        "ban-user": f"/admin/reports/{user_report_id}/ban-user",
        "ban": f"admin/users/{target_id}/ban",
        "unban": f"admin/users/{banned_id}/unban"
    }
    
    response = client.post(paths[action])
    assert response.status_code == 403
    test_db.session.expire_all()
    assert test_db.session.get(Item, item_id) is not None
    assert test_db.session.get(Report, post_report_id).status == "open"
    assert test_db.session.get(Report, user_report_id).status == "open"
    assert test_db.session.get(User, target_id).is_banned is False
    assert test_db.session.get(User, banned_id).is_banned is True

def test_dismiss_open_report(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    admin_id = _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    report_id = _create_report(test_db, reporter_id, target_item_id=item_id)
    _login(client, owner_id)

    response = client.post(f"/admin/reports/{report_id}/dismiss")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/reports/")
    test_db.session.expire_all()
    report = test_db.session.get(Report, report_id)
    assert report.status == "dismissed"
    assert report.reviewer_id == admin_id
    assert report.reviewed_at is not None

def test_dismissing_nonexistent_report_returns_404(client, test_db):
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    _login(client, "admin@example.edu")

    response = client.post("/admin/reports/9999/dismiss")
    assert response.status_code == 404

def test_cannot_review_closed_report(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id)
    report_id = _create_report(test_db, reporter_id, target_item_id=item_id, status="dismissed")
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/reports/{report_id}/dismiss")
    assert response.status_code == 409

def test_deleted_post_closes_all_reported_posts(client, test_db, monkeypatch):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    second_reporter_id = _create_user(test_db, "reporter2@example.edu", "Reporter2")
    admin_id = _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    owner_id = _create_user(test_db, "owner@example.edu", "Owner")
    item_id = _create_item(test_db, owner_id, title="Removed listing", photo_key="items/test-photo.jpg")
    first_report_id = _create_report(test_db, reporter_id, target_item_id=item_id, reason="spam")
    second_report_id = _create_report(test_db, second_reporter_id, target_item_id=item_id, reason="duplicate")
    dismissed_report_id = _create_report(test_db, second_reporter_id, target_item_id=item_id, reason="other", status="dismissed")
    removed_photos = []
    monkeypatch.setattr("app.reports.pages.remove_stored_photo", lambda key: removed_photos.append(key))
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/reports/{first_report_id}/delete-post")
    assert response.status_code == 302
    assert removed_photos == ["items/test-photo.jpg"]
    test_db.session.expire_all()
    assert test_db.session.get(Item, item_id) is None

    for report_id in (first_report_id, second_report_id):
        report = test_db.session.get(Report, report_id)
        assert report.status == "actioned"
        assert report.reviewer_id == admin_id
        assert report.reviewed_at is not None
        assert report.target_item_id is None

    dismissed = test_db.session.get(Report, dismissed_report_id)
    assert dismissed.status == "dismissed"
    assert dismissed.reviewer_id is None
    assert dismissed.target_item_id is None

def test_deleting_report_with_missing_post_returns_409(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    report_id = _create_report(test_db, reporter_id, target_item_id=None)
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/reports/{report_id}/delete-post")
    assert response.status_code == 409
    assert test_db.session.get(Report, report_id).status == "open"

def test_ban_user_from_report(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    admin_id = _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    target_id = _create_user(test_db, "target@example.edu", "Target")
    report_id = _create_report(test_db, reporter_id, target_user_id=target_id, reason="harassment")
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/reports/{report_id}/ban-user")
    assert response.status_code == 302
    test_db.session.expire_all()
    assert test_db.session.get(User, target_id).is_banned is True
    
    report = test_db.session.get(Report, report_id)
    assert report.status == "actioned"
    assert report.reviewer_id == admin_id
    assert report.reviewed_at is not None

def test_cannot_ban_admin_account(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    admin_id = _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    report_id = _create_report(test_db, reporter_id, target_user_id=admin_id)
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/reports/{report_id}/ban-user")
    assert response.status_code == 403
    test_db.session.expire_all()
    assert test_db.session.get(User, admin_id).is_banned is False
    assert test_db.session.get(Report, report_id).status == "open"

def test_banning_nonexistent_user_returns_409(client, test_db):
    reporter_id = _create_user(test_db, "reporter@example.edu", "Reporter")
    _create_user(test_db, "admin@example.edu", "Admin", is_admin=True)
    target_id = _create_user(test_db, "target@example.edu", "Target")
    report_id = _create_report(test_db, reporter_id, target_user_id=target_id)
    test_db.session.delete(test_db.session.get(User, target_id))
    test_db.session.commit()
    _login(client, "admin@example.edu")

    response = client.post(f"/admin/reports/{report_id}/ban-user")
    assert response.status_code == 409
    assert test_db.session.get(Report, report_id).status == "open"