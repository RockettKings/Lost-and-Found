from . import validate
from . import strip_metadata
from . import encode_photo


# Input: a photo as a file path or an uploaded file object.
# Output: the cleaned photo as JPEG bytes (no GPS or other metadata, rotation
#         applied), ready to hand to save_photo.
# Raises: errors.PhotoError (a ValueError) if the photo is rejected. Print
#         the error to see what went wrong and what to do next.
def process_photo(image):
    validate.check(image)
    with strip_metadata.strip_metadata(image) as clean:
        return encode_photo.to_jpeg_bytes(clean)


def process_upload(image):
    """Prepare a bounded JPEG for storage without decoding the original twice."""
    with validate.open_validated(image, reduce_jpeg=True) as decoded:
        with strip_metadata.clean_image(decoded) as clean:
            return encode_photo.to_jpeg_bytes(clean)
