import os
import io
from contextlib import contextmanager

from PIL import Image
from pillow_heif import register_heif_opener
from .photo_settings import ALLOWED_FORMATS
from .photo_settings import MAX_PIXELS
from .photo_settings import MAX_PHOTO_EDGE
from .photo_settings import MAX_SIZE
from . import errors

register_heif_opener()


# Input: a file path or an uploaded file object.
# Output: True if the file is MAX_SIZE bytes or smaller, otherwise False.
#         Reads the real byte size without decoding the image.
# Raises: OSError if a path does not exist or cannot be read.
def max_size(image) -> bool:
    if isinstance(image, (str, os.PathLike)):
        size = os.path.getsize(image)
    else:
        image.seek(0, os.SEEK_END)
        size = image.tell()
        image.seek(0)

    return size <= MAX_SIZE


# Input: a file path or an uploaded file object.
# Output: a fully loaded PIL image if the file is a readable image, otherwise
#         None (not an image, empty, truncated, or damaged in any way).
# Raises: errors.PhotoError (TOO_MANY_PIXELS) if width x height is over
#         MAX_PIXELS. This is checked from the file header, before any pixels
#         are decoded, so a tiny file that expands into a huge image is stopped.
def path(image_path, *, reduce_jpeg=False):
    try:
        image = Image.open(image_path)  # reads the header only
    except Image.DecompressionBombError:
        raise errors.too_many_pixels()
    except Exception:  # any decoder can fail in its own way on hostile files
        return None

    width, height = image.size
    if width * height > MAX_PIXELS:
        image.close()
        raise errors.too_many_pixels()

    try:
        if reduce_jpeg and image.format == "JPEG" and max(width, height) > MAX_PHOTO_EDGE:
            edge = max(width, height)
            target_size = (max(1, width * MAX_PHOTO_EDGE // edge),
                           max(1, height * MAX_PHOTO_EDGE // edge))
            image.draft("RGB", target_size)
        image.load()  # full decode, so truncated files fail here
    except Exception:
        image.close()
        return None

    return image


# Input: a loaded PIL image (the output of path()).
# Output: True if its format is in ALLOWED_FORMATS, otherwise False.
def format(image) -> bool:
    return image.format in ALLOWED_FORMATS


# Input: a file path or an uploaded file object.
# Output: a readable PIL image, closed when the caller leaves the context.
# Raises: errors.PhotoError with a message saying what is wrong and what to do
#         next (FILE_NOT_FOUND, TOO_LARGE, TOO_MANY_PIXELS, NOT_AN_IMAGE or
#         UNSUPPORTED_FORMAT).
@contextmanager
def open_validated(image_path, *, reduce_jpeg=False):
    try:
        small_enough = max_size(image_path)
    except OSError:  # missing or unreadable file
        raise errors.file_not_found()

    if not small_enough:
        raise errors.too_large()

    # Keep Pillow from closing the caller's upload stream.
    validation_source = image_path
    validation_stream = None

    if not isinstance(image_path, (str, os.PathLike)):
        try:
            image_path.seek(0)
            validation_stream = io.BytesIO(image_path.read())
            image_path.seek(0)
        except (OSError, ValueError):
            raise errors.file_not_found()

        validation_source = validation_stream

    image = None

    try:
        image = path(validation_source, reduce_jpeg=reduce_jpeg)

        if image is None:
            raise errors.not_an_image()

        if not format(image):
            raise errors.unsupported_format(image.format)

        yield image
    finally:
        if image is not None:
            image.close()

        if validation_stream is not None:
            validation_stream.close()


def check(image_path):
    """Raise PhotoError if an upload fails validation."""
    with open_validated(image_path):
        pass


# Input: a file path or an uploaded file object.
# Output: True if the photo is acceptable, otherwise False. Use check() when
#         you need to know why it was rejected.
def photo(image_path) -> bool:
    try:
        check(image_path)
    except errors.PhotoError:
        return False

    return True
