# ============================================================================
# Prologue
# Name:          tests/test_photo_path_integration.py
# Description:   Req 5g, local half: runs the photo path end to end before
#                every deploy. Checks that a photo post is saved and shown,
#                the stored bytes have no GPS or EXIF, a text file renamed
#                .jpg is refused, and the category guess fills or leaves the
#                field correctly.
# Inputs:        pytest fixtures (client, app, test_db) and a faked S3 upload.
# Outputs:       Pass/fail results.
# Errors/notes:  None beyond failing assertions. Never touches real S3.
# Collaborators: None
# Author:        Jaycob Campos
# Created:       2026-12-05
# Revised:       None
# ============================================================================
"""Requirement 5g: the photo path, end to end, before every deploy.

This is the local pre-deploy half of Requirement 5g. The official check is the
manual one on the hosted site after the final deploy, with its results in the
Sprint 3 meeting log. These tests run the same four checks here first, so a
broken photo path is caught before it reaches the hosted site:

  1. A post with a photo runs through process_photo(), is saved with
     save_photo(), and shows on the detail page.
  2. The saved photo has no GPS data (and no EXIF at all).
  3. A non-image upload is rejected and nothing is saved.
  4. The model's guess fills the category, or it stays blank on the fallback,
     and the poster can change it afterwards (Requirement 11).

Everything goes through the real routes, the real process_photo() and the real
save_photo(). Only the boto3 client is faked: put_object records the bytes it
was handed, so the test can open exactly what would have gone to S3, and the
presigned URL is a fixed string. For check 4, predict() is faked with a high
and a low guess, and the model failure is faked by making load_model() raise,
so the real predict() still does its own "no guess" handling.

Deliberately adds no fixtures to conftest.py and changes no teammate's files.
"""

import io
import re
from unittest.mock import Mock

import pytest
from PIL import ExifTags, Image

from app import model as model_module
from app import storage
from app.posts import photos as post_photos
from app.models import Item
from app.photo_pipeline import errors
from app.photo_pipeline import strip_metadata

GOOD_PASSWORD = "correct-horse-battery"

SIGNED_URL = "https://bucket.example/signed-photo"


def _account(client, app, email="photo-path@example.edu"):
    # Same sign-up as test_category_guess.py. app is unused but kept so the
    # call sites read the same as the other test files.
    client.post("/auth/register", data={
        "username": email.split("@")[0].replace("-", ""), "email": email,
        "password": GOOD_PASSWORD, "confirm": GOOD_PASSWORD,
    }, follow_redirects=True)


def _form(**overrides):
    data = {
        "title": "Black wallet", "description": "Black leather wallet",
        "category": "wallet", "listing_type": "found",
        "general_location": "Union", "date_reported": "2026-12-05",
    }
    data.update(overrides)
    return data


def _gps_jpeg_bytes():
    """A small JPEG carrying real GPS EXIF tags (Lawrence, KS), like a phone photo."""
    exif = Image.Exif()
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps[ExifTags.GPS.GPSLatitudeRef] = "N"
    gps[ExifTags.GPS.GPSLatitude] = (38.0, 57.0, 0.0)
    gps[ExifTags.GPS.GPSLongitudeRef] = "W"
    gps[ExifTags.GPS.GPSLongitude] = (95.0, 15.0, 0.0)
    exif[ExifTags.IFD.GPSInfo] = gps
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), "red").save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def _photo_form(photo_bytes, filename="wallet.jpg", **overrides):
    data = _form(**overrides)
    data["photo"] = (io.BytesIO(photo_bytes), filename)
    return data


def _guess(client, photo_bytes):
    return client.post("/api/posts/category-guess",
                       data={"photo": (io.BytesIO(photo_bytes), "item.jpg")},
                       content_type="multipart/form-data")


def _item_count(test_db):
    return len(test_db.session.execute(test_db.select(Item)).all())


@pytest.fixture
def s3(monkeypatch):
    # The only fake in the photo path: everything before put_object is real.
    client = Mock()
    client.generate_presigned_url.return_value = SIGNED_URL
    monkeypatch.setattr(storage.boto3, "client", Mock(return_value=client))
    return client


# --- 5g check 1: a photo post is saved and shows on the detail page ----------

def test_photo_post_is_saved_with_save_photo_and_shows_on_the_detail_page(client, app, test_db, s3, monkeypatch):
    # Wrap the real save_photo() so the test proves it ran, not just that
    # something with the same key format called put_object.
    save_calls = []
    real_save_photo = post_photos.save_photo

    def spy_save_photo(clean_jpeg):
        save_calls.append(clean_jpeg)
        return real_save_photo(clean_jpeg)

    monkeypatch.setattr(post_photos, "save_photo", spy_save_photo)

    _account(client, app)
    created = client.post("/api/posts/", data=_photo_form(_gps_jpeg_bytes(), listing_type="found"))
    assert created.status_code == 201

    saved = test_db.session.get(Item, created.json["post"]["id"])
    # The key format only save_photo() produces, and the same key S3 was given.
    assert re.fullmatch(r"items/[a-f0-9]{32}\.jpg", saved.photo_key)
    assert s3.put_object.call_count == 1
    assert s3.put_object.call_args.kwargs["Key"] == saved.photo_key
    assert s3.put_object.call_args.kwargs["ContentType"] == "image/jpeg"
    assert len(save_calls) == 1
    assert save_calls[0] == s3.put_object.call_args.kwargs["Body"]

    # The detail page is a shell that posts.js fills from the API, so the page
    # must load and point at this post, and the API must carry the photo URL.
    page = client.get(f"/posts/{saved.id}")
    assert page.status_code == 200
    assert f'data-post-id="{saved.id}"'.encode() in page.data
    assert b"/static/posts.js" in page.data

    detail = client.get(f"/api/posts/{saved.id}")
    assert detail.status_code == 200
    assert detail.json["post"]["photo_url"] == SIGNED_URL
    # The URL is signed for this post's own photo, not some other key.
    signed_params = s3.generate_presigned_url.call_args.kwargs["Params"]
    assert signed_params["Key"] == saved.photo_key


# --- 5g check 2: the stored photo has no GPS and no EXIF ----------------------

def test_bytes_sent_to_storage_have_no_gps_and_no_exif(client, app, test_db, s3):
    original = _gps_jpeg_bytes()
    # Without this the test could pass on a photo that never had GPS to begin with.
    assert strip_metadata.has_gps(io.BytesIO(original)) is True

    _account(client, app)
    created = client.post("/api/posts/", data=_photo_form(original))
    assert created.status_code == 201

    uploaded = s3.put_object.call_args.kwargs["Body"]
    assert uploaded != original
    assert strip_metadata.has_gps(io.BytesIO(uploaded)) is False
    with Image.open(io.BytesIO(uploaded)) as stored:
        assert stored.format == "JPEG"
        assert len(stored.getexif()) == 0


# --- 5g check 3: a non-image is rejected and nothing is saved -----------------

def test_text_file_renamed_to_jpg_is_rejected_and_nothing_is_saved(client, app, test_db, s3):
    _account(client, app)
    response = client.post("/api/posts/", data=_photo_form(b"this is not an image", "notes.jpg"))

    assert response.status_code == 400
    assert response.json["errors"]["photo"] == str(errors.not_an_image())
    s3.put_object.assert_not_called()
    assert _item_count(test_db) == 0


# --- 5g check 4: the guess fills the category, or leaves it blank -------------

def test_confident_guess_fills_the_category_from_the_cleaned_photo(client, app, test_db, s3, monkeypatch):
    seen = []

    def confident(image_bytes):
        seen.append(image_bytes)
        return "wallet", 0.93

    _account(client, app)
    monkeypatch.setattr(model_module, "predict", confident)
    response = _guess(client, _gps_jpeg_bytes())

    assert response.status_code == 200
    assert response.json == {"category": "wallet", "confidence": 0.93}
    # The model sees the same cleaned bytes that get stored, never the raw upload.
    assert strip_metadata.has_gps(io.BytesIO(seen[0])) is False
    # The guess route never stores anything.
    s3.put_object.assert_not_called()


def test_low_confidence_guess_leaves_the_category_blank(client, app, test_db, s3, monkeypatch):
    _account(client, app)
    monkeypatch.setattr(model_module, "predict", lambda _bytes: ("wallet", 0.21))
    response = _guess(client, _gps_jpeg_bytes())

    assert response.status_code == 200
    assert response.json["category"] is None
    # The confidence proves the model was asked and then the threshold said no,
    # rather than the route failing before it ever reached the model.
    assert response.json["confidence"] == 0.21


def test_model_failure_leaves_the_category_blank_instead_of_erroring(client, app, test_db, s3, monkeypatch):
    load_calls = []

    def explode():
        load_calls.append(True)
        raise RuntimeError("model unavailable")

    _account(client, app)
    # Faked one level below predict(), so predict()'s own error handling is what
    # turns the failure into "no guess", the way it would on the hosted site.
    monkeypatch.setattr(model_module, "_model", None)
    monkeypatch.setattr(model_module, "load_model", explode)
    response = _guess(client, _gps_jpeg_bytes())

    assert response.status_code == 200
    assert response.json["category"] is None
    # Without this, a route that failed before the model would also pass.
    assert load_calls == [True]


def test_poster_can_change_the_guessed_category_but_not_to_an_off_list_one(client, app, test_db, s3, monkeypatch):
    """Requirement 11: the guess is only a suggestion the poster can edit later."""
    _account(client, app)
    monkeypatch.setattr(model_module, "predict", lambda _bytes: ("wallet", 0.93))
    guessed = _guess(client, _gps_jpeg_bytes()).json["category"]

    created = client.post("/api/posts/", data=_photo_form(_gps_jpeg_bytes(), category=guessed))
    assert created.status_code == 201
    post_id = created.json["post"]["id"]
    assert created.json["post"]["category"] == "wallet"

    changed = client.patch(f"/api/posts/{post_id}", json={"category": "purse"})
    assert changed.status_code == 200
    assert changed.json["post"]["category"] == "purse"

    refused = client.patch(f"/api/posts/{post_id}", json={"category": "spaceship"})
    assert refused.status_code == 400
    assert refused.json["errors"]["category"] == "Choose a category from the list."
    test_db.session.expire_all()
    assert test_db.session.get(Item, post_id).category == "purse"
