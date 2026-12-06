"""Removing a post's photo from the edit form."""

from io import BytesIO
from pathlib import Path

from app.models import Item
from tests.test_posts import _create_item, _create_user, _login

PHOTO_KEY = "items/" + "a" * 32 + ".jpg"
FORM_HTML = Path(__file__).resolve().parents[1] / "app" / "templates" / "posts" / "form.html"
STYLE_CSS = Path(__file__).resolve().parents[1] / "app" / "static" / "style.css"


def _post_with_photo(test_db):
    user_id = _create_user(test_db, "owner@example.edu")
    post_id = _create_item(test_db, user_id, category="backpack")
    test_db.session.get(Item, post_id).photo_key = PHOTO_KEY
    test_db.session.commit()
    return post_id


def _edit_form(**overrides):
    """The fields the browser's edit form sends, including an empty file input."""
    data = {
        "title": "Backpack", "description": "Blue backpack", "category": "backpack",
        "listing_type": "lost", "general_location": "Library", "date_reported": "2026-11-08",
        "photo": (BytesIO(b""), ""),
    }
    data.update(overrides)
    return data


def test_ticking_remove_photo_clears_the_photo(client, test_db):
    post_id = _post_with_photo(test_db)
    _login(client, "owner@example.edu")

    response = client.patch(f"/api/posts/{post_id}", content_type="multipart/form-data",
                            data=_edit_form(remove_photo="true"))

    assert response.status_code == 200
    assert response.get_json()["post"]["photo_url"] is None
    test_db.session.expire_all()
    assert test_db.session.get(Item, post_id).photo_key is None


def test_saving_without_ticking_keeps_the_photo(client, test_db):
    post_id = _post_with_photo(test_db)
    _login(client, "owner@example.edu")

    response = client.patch(f"/api/posts/{post_id}", content_type="multipart/form-data",
                            data=_edit_form(title="Renamed"))

    assert response.status_code == 200
    test_db.session.expire_all()
    assert test_db.session.get(Item, post_id).photo_key == PHOTO_KEY


def test_remove_and_replace_together_is_refused(client, test_db):
    post_id = _post_with_photo(test_db)
    _login(client, "owner@example.edu")

    response = client.patch(f"/api/posts/{post_id}", content_type="multipart/form-data",
                            data=_edit_form(remove_photo="true",
                                            photo=(BytesIO(b"\xff\xd8\xff\xe0data"), "new.jpg")))

    assert response.status_code == 400
    test_db.session.expire_all()
    assert test_db.session.get(Item, post_id).photo_key == PHOTO_KEY


def test_remove_photo_checkbox_starts_hidden_and_hidden_is_enforced():
    """The checkbox was always visible because `.checkbox { display: flex }` beat the
    `hidden` attribute; the global [hidden] rule keeps it hidden until a photo exists."""
    form = FORM_HTML.read_text()
    assert 'id="remove-photo-label" hidden' in form
    css = STYLE_CSS.read_text()
    assert "[hidden] {\n  display: none !important;\n}" in css
