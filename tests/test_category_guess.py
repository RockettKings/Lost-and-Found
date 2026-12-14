# ============================================================================
# Prologue
# Name:          tests/test_category_guess.py
# Description:   Req 13 tests: the model's accuracy on the 93 held-out sample
#                photos, and the post form's category prefill (threshold,
#                missing weights, bad uploads, guess is only a suggestion).
# Inputs:        pytest fixtures (client, app, test_db) and
#                tests/sample_photos/. Real-model tests use the weights file
#                and are skipped without it.
# Outputs:       Pass/fail results; the accuracy and precision measured are
#                recorded as test properties.
# Errors/notes:  Fails when accuracy or precision drops under the floors in
#                documents/model-decisions.md.
# Collaborators: Lydia Peng (added the Req 13 sample-photo accuracy tests);
#                Claude Opus 5 (AI assistant; co-author on commit f60b66c)
# Author:        Jaycob Campos
# Created:       2026-11-20
# Revised:       2026-12-05 Lydia Peng: added the sample-photo accuracy and
#                precision tests
# ============================================================================
"""Req 13: held-out category accuracy and the post form's category prefill.

Real predictions use the fixed 93-photo test fixture. Form tests use fakes and
still run without a checkpoint. Acceptance targets were set by the ML lead in
documents/model-decisions.md; they are not inferred from the test results.
"""

import csv
import io
import os
from collections import Counter
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image

from app import model as model_module
from app.categories import CATEGORIES


GOOD_PASSWORD = "correct-horse-battery"
SAMPLE_ROOT = Path(__file__).with_name("sample_photos")
SAMPLE_PHOTOS = tuple(sorted(SAMPLE_ROOT.glob("*/*.jpg")))
MIN_SAMPLE_ACCURACY = 0.70
MIN_PREFILL_PRECISION = 0.90


@pytest.fixture(scope="module")
def real_model_weights():
    """Honor the same optional checkpoint override as the application."""
    path = Path(os.getenv("MODEL_WEIGHTS_PATH") or model_module.DEFAULT_WEIGHTS)
    if not path.is_file():
        pytest.skip(f"Req 13 real-model tests: model weights not found at {path}")
    return path


@pytest.fixture(scope="module")
def sample_predictions(real_model_weights):
    # Share the inference work across the three acceptance checks. Each photo
    # still goes through the public predict(image_bytes) interface separately.
    assert SAMPLE_PHOTOS, "Req 13 requires the labeled tests/sample_photos fixture."
    return [
        (photo.relative_to(SAMPLE_ROOT).as_posix(), photo.parent.name,
         *model_module.predict(photo.read_bytes()))
        for photo in SAMPLE_PHOTOS
    ]


def test_labeled_sample_fixture_is_complete_and_has_attribution():
    """Keep the fixed evaluation set intact, even when weights are unavailable.

    The ML lead documents the held-out split provenance in the fixture README.
    These checks validate the supplied files and labels without a training run.
    """
    assert Counter(photo.parent.name for photo in SAMPLE_PHOTOS) == Counter(
        {category: 3 for category in CATEGORIES}
    ), "Expected three held-out photos for every trained category."
    with (SAMPLE_ROOT / "ATTRIBUTION.csv").open(newline="", encoding="utf-8") as source:
        attribution = list(csv.DictReader(source))
    expected_files = {photo.relative_to(SAMPLE_ROOT).as_posix(): photo.parent.name
                      for photo in SAMPLE_PHOTOS}
    assert len(attribution) == len(expected_files) == 93
    assert {row["file"]: row["category"] for row in attribution} == expected_files


def test_sample_predictions_return_valid_categories_and_confidences(sample_predictions):
    for filename, _expected, category, confidence in sample_predictions:
        assert category in CATEGORIES, f"{filename}: unexpected category {category!r}"
        assert 0.0 <= confidence <= 1.0, f"{filename}: invalid confidence {confidence!r}"


def test_sample_predictions_meet_minimum_accuracy(sample_predictions, record_property):
    correct = sum(category == expected for _, expected, category, _ in sample_predictions)
    total = len(sample_predictions)
    accuracy = correct / total
    record_property("sample_correct", correct)
    record_property("sample_total", total)
    record_property("sample_accuracy", accuracy)
    assert accuracy >= MIN_SAMPLE_ACCURACY, (
        f"Req 13: {correct}/{total} photos correct ({accuracy:.1%}); "
        f"minimum accuracy is {MIN_SAMPLE_ACCURACY:.0%}."
    )


def test_confident_sample_predictions_meet_minimum_precision(sample_predictions, record_property):
    confident = [result for result in sample_predictions
                 if result[3] >= model_module.CONFIDENCE_THRESHOLD]
    assert confident, "No sample prediction met the prefill confidence threshold."
    correct = sum(category == expected for _, expected, category, _ in confident)
    precision = correct / len(confident)
    record_property("confident_correct", correct)
    record_property("confident_total", len(confident))
    record_property("prefill_precision", precision)
    assert precision >= MIN_PREFILL_PRECISION, (
        f"Req 13: {correct}/{len(confident)} confident guesses correct ({precision:.1%}); "
        f"minimum precision is {MIN_PREFILL_PRECISION:.0%}."
    )


def _jpeg_bytes(colour="blue", size=(64, 64)):
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, format="JPEG")
    return buffer.getvalue()


def _account(client, email="guesser@example.edu"):
    client.post("/auth/register", data={
        "username": email.split("@")[0], "email": email, "password": GOOD_PASSWORD, "confirm": GOOD_PASSWORD,
    }, follow_redirects=True)


def _upload(client, data=None):
    payload = {"photo": (io.BytesIO(_jpeg_bytes()), "item.jpg")}
    payload.update(data or {})
    return client.post("/api/posts/category-guess", data=payload,
                       content_type="multipart/form-data")


# --- 5e: predict() ----------------------------------------------------------

def test_unreadable_input_returns_no_category_instead_of_raising():
    assert model_module.predict(b"this is not an image") == (None, 0.0)
    assert model_module.predict(b"") == (None, 0.0)


def test_missing_weights_file_degrades_to_no_guess(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_WEIGHTS_PATH", str(tmp_path / "absent.pt"))
    monkeypatch.setattr(model_module, "_model", None)
    # A real JPEG, but nothing to load: still no exception.
    assert model_module.predict(_jpeg_bytes()) == (None, 0.0)


def test_labels_match_the_app_category_list():
    """The model's index order must be the app's vocabulary, or 5f fills a
    category that app/posts/routes.py then rejects."""
    assert model_module.LABELS == sorted(CATEGORIES)
    assert set(model_module.LABELS) == CATEGORIES


@pytest.mark.parametrize("confidence,expected", [(0.95, "wallet"), (0.10, None)])
def test_guess_for_form_applies_the_threshold(monkeypatch, confidence, expected):
    monkeypatch.setattr(model_module, "predict", lambda _bytes: ("wallet", confidence))
    category, reported = model_module.guess_for_form(b"ignored")
    assert category == expected
    assert reported == confidence


def test_threshold_is_in_range():
    assert 0.0 < model_module.CONFIDENCE_THRESHOLD < 1.0


def test_real_checkpoint_loads_and_predicts(real_model_weights):
    """Guards against app/model.py's architecture drifting from cnn.py's."""
    category, confidence = model_module.predict(_jpeg_bytes())
    assert category in CATEGORIES
    assert 0.0 <= confidence <= 1.0


# --- 5f: the form endpoint --------------------------------------------------

def test_guess_endpoint_requires_login(client):
    assert _upload(client).status_code == 401


@pytest.mark.parametrize("prediction,expected", [
    pytest.param(("wallet", 0.93), "wallet", id="high-confidence"),
    pytest.param(("wallet", model_module.CONFIDENCE_THRESHOLD), "wallet", id="at-threshold"),
    pytest.param(("wallet", model_module.CONFIDENCE_THRESHOLD - 0.0001), None,
                 id="below-threshold"),
    pytest.param((None, 0.0), None, id="prediction-unavailable"),
])
def test_guess_endpoint_uses_prediction_and_threshold(client, app, monkeypatch, prediction, expected):
    _account(client)
    predict = Mock(return_value=prediction)
    monkeypatch.setattr(model_module, "predict", predict)
    response = _upload(client)
    assert response.status_code == 200
    assert response.json == {"category": expected, "confidence": round(prediction[1], 4)}
    predict.assert_called_once()
    # The public predictor receives validated image bytes, not the upload object.
    with Image.open(io.BytesIO(predict.call_args.args[0])) as photo:
        assert photo.format == "JPEG"


def test_low_confidence_leaves_the_category_blank(client, app, monkeypatch):
    _account(client)
    monkeypatch.setattr("app.posts.guess.guess_for_form", lambda _b: (None, 0.21))
    response = _upload(client)
    assert response.status_code == 200
    assert response.json["category"] is None


def test_model_failure_never_blocks_the_form(client, app, monkeypatch):
    """5f: a model failure leaves the field blank, it does not error the page."""
    def explode(_bytes):
        raise RuntimeError("model unavailable")

    _account(client)
    monkeypatch.setattr(model_module, "load_model", explode)
    monkeypatch.setattr(model_module, "_model", None)
    response = _upload(client)
    assert response.status_code == 200
    assert response.json["category"] is None


def test_non_image_upload_gets_no_guess_and_no_error(client, app):
    _account(client)
    response = client.post("/api/posts/category-guess", data={
        "photo": (io.BytesIO(b"not a picture"), "fake.jpg"),
    }, content_type="multipart/form-data")
    assert response.status_code == 200
    assert response.json["category"] is None


def test_missing_photo_field_is_not_an_error(client, app):
    _account(client)
    response = client.post("/api/posts/category-guess", data={},
                           content_type="multipart/form-data")
    assert response.status_code == 200
    assert response.json == {"category": None, "confidence": 0.0}


def test_guessed_category_is_only_a_suggestion(client, app, test_db, monkeypatch):
    """Requirement 11: whatever the guess was, the submitted category is saved."""
    _account(client)
    monkeypatch.setattr("app.posts.guess.guess_for_form", lambda _b: ("wallet", 0.99))
    assert _upload(client).json["category"] == "wallet"

    created = client.post("/api/posts/", json={
        "title": "Found keys", "description": "By the library door",
        "category": "keys", "listing_type": "found",
        "general_location": "Library", "date_reported": "2026-11-19",
    })
    assert created.status_code == 201
    assert created.json["post"]["category"] == "keys"
