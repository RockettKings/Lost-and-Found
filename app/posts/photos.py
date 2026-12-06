"""Bridge between uploaded files, E's image pipeline, and S3 storage."""

from botocore.exceptions import BotoCoreError, ClientError
from flask import current_app

from app.storage import delete_photo, save_photo

UPLOAD_FAILED = "We couldn't upload your photo. Please try again."


def store_uploaded_photo(upload):
    """Return (new_photo_key, error_message).

    An empty file input means that no replacement was requested. The image
    pipeline validates the actual file format, size, and dimensions. It resizes
    the photo and strips metadata before saving the JPEG.
    """
    if upload is None or not (getattr(upload, "filename", "") or "").strip():
        return None, None

    try:
        upload.stream.seek(0)
        from app.photo_pipeline.pipeline import process_upload

        cleaned_jpeg = process_upload(upload)
        return save_photo(cleaned_jpeg), None
    except ValueError as error:
        return None, str(error) or "Please choose a valid image."
    except (BotoCoreError, ClientError, RuntimeError):
        # The upload runs before the post is saved, so no row can point at a missing file.
        current_app.logger.exception("Could not upload a post photo to cloud storage.")
        return None, UPLOAD_FAILED
    finally:
        try:
            upload.stream.seek(0)
        except (AttributeError, OSError):
            pass


def remove_stored_photo(photo_key):
    if photo_key:
        delete_photo(photo_key)
