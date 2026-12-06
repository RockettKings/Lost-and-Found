"""Req 14: photo-search results, validation, fallbacks, and read-only storage."""

import io
import re
from datetime import timedelta
from unittest.mock import Mock

import pytest
from PIL import Image

from app import model as model_module
from app import storage
from app.extensions import db
from app.models import Item, User, utc_now
from app.pagination import MAX_PER_PAGE


PASSWORD = "photo search test password"
SEARCH_URL = "/api/posts/photo-search"


def photo_bytes(fmt="JPEG", metadata=False):
    output = io.BytesIO()
    options = {}
    if metadata:
        exif = Image.Exif()
        exif[274] = 6  # A phone photo rotated 90 degrees.
        exif[315] = "Private photo metadata"
        options["exif"] = exif
    Image.new("RGB", (64, 32), "blue").save(output, format=fmt, **options)
    return output.getvalue()


@pytest.fixture(autouse=True)
def prediction(monkeypatch):
    # All search tests run offline, independently of weights or model accuracy.
    predict = Mock(return_value=("wallet", 0.93))
    monkeypatch.setattr(model_module, "predict", predict)
    return predict


@pytest.fixture(autouse=True)
def cloud(monkeypatch):
    client = Mock()
    client.generate_presigned_url.side_effect = (
        lambda _method, Params, ExpiresIn: f"https://photos.example/{Params['Key']}"
    )
    monkeypatch.setattr(storage.boto3, "client", Mock(return_value=client))
    yield client
    # Existing result photos can receive signed URLs, but query photos must
    # never be uploaded or cause a stored photo to be deleted.
    client.put_object.assert_not_called()
    client.upload_file.assert_not_called()
    client.upload_fileobj.assert_not_called()
    client.delete_object.assert_not_called()


@pytest.fixture
def catalogue(app):
    with app.app_context():
        owner = User(email="owner@example.edu", username="owner")
        searcher = User(email="searcher@example.edu", username="searcher")
        searcher.set_password(PASSWORD)
        owner.password_hash = searcher.password_hash
        now = utc_now()
        # A mixed-case legacy category must match just like a current one.
        specifications = [
            ("older_wallet", "wallet", "found", False, 2, 2),
            ("newer_wallet", "wallet", "found", False, 0, 2),
            ("newest_wallet", "Wallet", "found", False, 0, 1),
            ("resolved_wallet", "wallet", "found", True, 0, 0),
            ("lost_wallet", "wallet", "lost", False, 0, 0),
            ("keys", "keys", "found", False, 1, 0),
            ("backpack", "backpack", "found", False, 1, 0),
        ]
        items = {
            name: Item(
                user=owner, title=name.replace("_", " ").title(),
                description="Found near the library", category=category,
                listing_type=listing_type, resolved=resolved, general_location="Library",
                date_reported=now.date() - timedelta(days=days),
                created_at=now - timedelta(hours=hours),
                photo_key=f"items/{index:032x}.jpg",
            )
            for index, (name, category, listing_type, resolved, days, hours)
            in enumerate(specifications, start=1)
        }
        db.session.add_all([owner, searcher, *items.values()])
        db.session.commit()
        return {**{name: item.id for name, item in items.items()}, "owner": owner.id}


@pytest.fixture
def search_client(client, catalogue):
    response = client.post("/auth/login", data={
        "identifier": "searcher@example.edu", "password": PASSWORD,
    })
    assert response.status_code == 302
    return client


def item_state(app):
    with app.app_context():
        return db.session.execute(db.select(Item.__table__).order_by(Item.id)).all()


def search(client, app, photo=None, filename="query.jpg", **kwargs):
    data = {} if photo is None else {"photo": (io.BytesIO(photo), filename)}
    before = item_state(app)
    response = client.post(SEARCH_URL, data=data, content_type="multipart/form-data", **kwargs)
    assert item_state(app) == before, "Photo search must not create or modify a saved Item."
    return response


def assert_keyword_fallback(response, client):
    assert response.status_code == 200
    data = response.get_json()
    assert data["fallback"] is True
    assert data["category"] is None
    assert data["posts"] == [] and data["total"] == 0
    assert "keyword" in data["message"].lower()
    assert data["keyword_search_url"] == "/"
    assert client.get(data["keyword_search_url"]).status_code == 200


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
@pytest.mark.parametrize("category", ["wallet", "keys"])
def test_search_returns_only_open_found_matches_newest_first(
    app, search_client, catalogue, prediction, cloud, category, fmt,
):
    prediction.return_value = (category, 0.93)
    response = search(search_client, app, photo_bytes(fmt), f"query.{fmt.lower()}")
    assert response.status_code == 200
    data = response.get_json()
    expected = ([catalogue["newest_wallet"], catalogue["newer_wallet"], catalogue["older_wallet"]]
                if category == "wallet" else [catalogue["keys"]])
    assert [post["id"] for post in data["posts"]] == expected
    assert data["total"] == len(expected)
    assert data["category"] == category and data["confidence"] == 0.93
    assert data["fallback"] is False
    assert all(post["listing_type"] == "found" and not post["resolved"] for post in data["posts"])
    assert all(post["category"].lower() == category for post in data["posts"])
    assert all(post["photo_url"].startswith("https://photos.example/items/") for post in data["posts"])
    assert cloud.generate_presigned_url.call_count == len(expected)
    prediction.assert_called_once()


def test_search_with_no_matching_posts_is_not_a_model_failure(app, search_client, prediction):
    prediction.return_value = ("charger", 0.95)
    response = search(search_client, app, photo_bytes())
    assert response.status_code == 200
    data = response.get_json()
    assert data["category"] == "charger" and data["fallback"] is False
    assert data["posts"] == [] and data["total"] == 0
    prediction.assert_called_once()


def test_search_caps_results_and_reports_the_full_matching_total(
    app, search_client, catalogue, prediction,
):
    with app.app_context():
        now = utc_now()
        posts = [Item(
            user_id=catalogue["owner"], title=f"Found hat {index}", description="A hat",
            category="hat", listing_type="found", general_location="Library",
            date_reported=now.date(), created_at=now,
        ) for index in range(MAX_PER_PAGE + 5)]
        db.session.add_all(posts)
        db.session.commit()
        expected = [post.id for post in reversed(posts)][:MAX_PER_PAGE]
    prediction.return_value = ("hat", 0.93)
    response = search(search_client, app, photo_bytes())
    assert response.status_code == 200
    assert [post["id"] for post in response.json["posts"]] == expected
    assert response.json["total"] == MAX_PER_PAGE + 5


@pytest.mark.parametrize("confidence", [0.0, model_module.CONFIDENCE_THRESHOLD - 0.0001])
def test_low_confidence_offers_keyword_search(app, search_client, prediction, confidence):
    prediction.return_value = ("wallet", confidence)
    response = search(search_client, app, photo_bytes())
    assert_keyword_fallback(response, search_client)
    assert response.json["confidence"] == round(confidence, 4)
    prediction.assert_called_once()


def test_confidence_at_the_threshold_returns_matches(app, search_client, prediction):
    prediction.return_value = ("wallet", model_module.CONFIDENCE_THRESHOLD)
    response = search(search_client, app, photo_bytes())
    assert response.status_code == 200
    assert response.json["fallback"] is False
    assert response.json["posts"]


def test_unavailable_model_offers_keyword_search(app, search_client, prediction):
    prediction.return_value = (None, 0.0)
    response = search(search_client, app, photo_bytes())
    assert_keyword_fallback(response, search_client)
    assert response.json["confidence"] == 0.0
    prediction.assert_called_once()


def test_model_exception_offers_keyword_search(app, search_client, prediction):
    prediction.side_effect = RuntimeError("Simulated model failure")
    response = search(search_client, app, photo_bytes())
    assert_keyword_fallback(response, search_client)
    prediction.assert_called_once()


@pytest.mark.parametrize("content,filename", [
    pytest.param(b"Not a photo", "notes.txt", id="text-file"),
    pytest.param(b"Not a photo", "renamed.jpg", id="renamed-text-file"),
    pytest.param(b"\xff\xd8\xffbroken", "broken.jpg", id="damaged-photo"),
    pytest.param(b"", "empty.jpg", id="empty-file"),
])
def test_invalid_photo_is_rejected_before_prediction(
    app, search_client, prediction, content, filename,
):
    response = search(search_client, app, content, filename)
    assert response.status_code == 400
    assert response.json["errors"]["photo"]
    prediction.assert_not_called()


@pytest.mark.parametrize("filename", [None, ""])
def test_missing_photo_is_rejected(app, search_client, prediction, filename):
    content = None if filename is None else photo_bytes()
    response = search(search_client, app, content, filename)
    assert response.status_code == 400
    assert response.json["errors"]["photo"]
    prediction.assert_not_called()


def test_unsupported_image_format_is_rejected(app, search_client, prediction):
    response = search(search_client, app, photo_bytes("GIF"), "query.gif")
    assert response.status_code == 400
    assert response.json["errors"]["photo"]
    prediction.assert_not_called()


def test_model_receives_a_cleaned_jpeg_instead_of_the_original_upload(
    app, search_client, prediction,
):
    original = photo_bytes(metadata=True)
    with Image.open(io.BytesIO(original)) as image:
        assert len(image.getexif()) > 0
    response = search(search_client, app, original)
    assert response.status_code == 200
    prediction.assert_called_once()
    cleaned = prediction.call_args.args[0]
    assert isinstance(cleaned, bytes) and cleaned != original
    with Image.open(io.BytesIO(cleaned)) as image:
        assert image.format == "JPEG" and image.size == (32, 64)
        assert len(image.getexif()) == 0


def test_search_requires_login(app, client, catalogue, prediction):
    response = search(client, app, photo_bytes())
    assert response.status_code == 401
    prediction.assert_not_called()


def test_search_requires_post(search_client, prediction):
    assert search_client.get(SEARCH_URL).status_code == 405
    prediction.assert_not_called()


def test_search_requires_a_valid_csrf_token_when_protection_is_enabled(
    app, search_client, prediction,
):
    app.config["WTF_CSRF_ENABLED"] = True
    response = search(search_client, app, photo_bytes())
    assert response.status_code == 400
    prediction.assert_not_called()
    page = search_client.get("/").get_data(as_text=True)
    token = re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)
    response = search(search_client, app, photo_bytes(), headers={"X-CSRFToken": token})
    assert response.status_code == 200
    assert response.json["fallback"] is False
    prediction.assert_called_once()
