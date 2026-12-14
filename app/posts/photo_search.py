# ============================================================================
# Prologue
# Name:          app/posts/photo_search.py
# Description:   Req 12: POST /api/posts/photo-search. Cleans an uploaded
#                photo, guesses its category, and returns the open found posts
#                in that category. Only found posts are returned, so nobody
#                can browse other people's lost belongings by photo.
# Inputs:        A logged-in user's multipart request with a 'photo' file.
# Outputs:       JSON {category, confidence, fallback, posts, total}: the
#                newest open found posts in the guessed category (capped at
#                MAX_PER_PAGE) and the full count. When the model is unsure,
#                fallback is true with a message and a link to keyword search.
# Errors/notes:  401 when not logged in; 400 when the photo is missing, too
#                large, or not an image. The search photo is never stored.
# Collaborators: None
# Author:        Jaycob Campos
# Created:       2026-12-05
# Revised:       None
# ============================================================================
"""Requirement 12: search open found posts by uploading a photo of the item.

The photo goes through the same validation as a post photo, the model guesses
its category, and the route returns the open found posts in that category.
Registered on the existing posts blueprint from app/posts/__init__.py, the same
way guess.py is, so app/posts/routes.py (Khang's) is not modified.

Only found posts are returned. Someone searching by photo lost the item, and
showing lost posts would let anyone upload a photo of anything and browse other
people's belongings. The search photo is never stored: no save_photo, no S3, no
Item, nothing written to disk.
"""

from flask import current_app, jsonify, request, url_for
from flask_login import current_user
from sqlalchemy import func

from app.extensions import db, limiter
from app.model import guess_for_form
from app.models import Item
from app.pagination import MAX_PER_PAGE
from app.photo_pipeline import errors as photo_errors
from app.photo_pipeline.pipeline import process_photo
from app.posts.routes import posts_bp
from app.serializers import serialize_item

FALLBACK_MESSAGE = ("We couldn't tell what this item is from the photo. "
                    "Try a keyword search instead.")


def _guess_category(cleaned_jpeg):
    """Return (category_or_None, confidence) for the cleaned photo.

    Deliberately never raises. predict() already degrades to no guess, but if
    anything unexpected still escapes, Requirement 12 treats it the same as a
    low confidence guess and offers keyword search instead of erroring.
    """
    try:
        return guess_for_form(cleaned_jpeg)
    except Exception:
        return None, 0.0


def _open_found_posts(category):
    """Return (posts, total) for the open found posts in one category.

    posts is capped at MAX_PER_PAGE, newest first with the same tiebreak as
    get_posts, and total is the uncapped count so the page can say how many
    there are in all.
    """
    conditions = (
        Item.listing_type == "found",
        Item.resolved.is_(False),
        # Case-insensitive, like get_posts, so an old "Wallet" row still matches.
        func.lower(Item.category) == category,
    )

    total = db.session.execute(
        db.select(func.count(Item.id)).where(*conditions)
    ).scalar_one()

    statement = db.select(Item).where(*conditions)
    statement = statement.order_by(
        Item.date_reported.desc(), Item.created_at.desc(), Item.id.desc())
    statement = statement.limit(MAX_PER_PAGE)
    items = db.session.execute(statement).scalars().all()

    viewer_is_admin = bool(current_user.is_admin)
    posts = []
    for item in items:
        posts.append(serialize_item(
            item, viewer_id=current_user.id, viewer_is_admin=viewer_is_admin))
    return posts, total


@posts_bp.post("/photo-search")
@limiter.limit("10 per minute")  # The model is CPU-heavy.
def photo_search():
    """Return the open found posts that match the category guessed from a photo.

    400 when no photo was sent or the pipeline rejects it, with the reason under
    errors.photo. When the guess is missing or below the confidence threshold,
    Requirement 12 is explicit that the user is offered keyword search instead,
    so this answers 200 with fallback true and no posts rather than an error.
    """
    if not current_user.is_authenticated:
        return jsonify(error="Authentication required."), 401

    upload = request.files.get("photo")
    if upload is None or not (getattr(upload, "filename", "") or "").strip():
        return jsonify(errors={"photo": "Choose a photo to search with."}), 400

    try:
        upload.stream.seek(0)
        # Same validation as a post photo, and the model sees the same cleaned,
        # EXIF-stripped bytes. The bytes stay in memory and are never saved.
        cleaned_jpeg = process_photo(upload)
    except ValueError as error:
        # PhotoError is a ValueError, and its message already tells the user
        # what to do next.
        return jsonify(errors={"photo": str(error)}), 400
    except Exception:
        # A few damaged photos pass validate.check() and then fail inside
        # strip_metadata (a corrupted EXIF block makes exif_transpose raise
        # TypeError or SyntaxError). That is still a bad upload, not a server
        # error, so it gets the same "not a photo" message instead of a 500.
        current_app.logger.exception("Photo search could not read the photo.")
        return jsonify(errors={"photo": str(photo_errors.not_an_image())}), 400
    finally:
        try:
            upload.stream.seek(0)
        except (AttributeError, OSError):
            pass

    category, confidence = _guess_category(cleaned_jpeg)
    confidence = round(confidence, 4)

    if category is None:
        return jsonify(
            category=None,
            confidence=confidence,
            fallback=True,
            message=FALLBACK_MESSAGE,
            keyword_search_url=url_for("index"),
            posts=[],
            total=0,
        ), 200

    posts, total = _open_found_posts(category)
    return jsonify(
        category=category,
        confidence=confidence,
        fallback=False,
        posts=posts,
        total=total,
    ), 200
