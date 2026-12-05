from PIL import ExifTags, Image, ImageOps
from pillow_heif import register_heif_opener
from .photo_settings import MAX_PHOTO_EDGE

register_heif_opener()


# Input: a file path, an uploaded file object, or an open PIL image.
# Output: True if the photo's EXIF data has GPS location entries, otherwise
#         False. Used by the tests to prove GPS is gone after stripping.
def has_gps(image) -> bool:
    if isinstance(image, Image.Image):
        return bool(image.getexif().get_ifd(ExifTags.IFD.GPSInfo))

    with Image.open(image) as img:
        return bool(img.getexif().get_ifd(ExifTags.IFD.GPSInfo))


# Input: a PIL image in any color mode (RGB, RGBA, palette, grayscale, CMYK...).
# Output: a PIL image in RGB mode. Transparent areas become white, because
#         JPEG cannot store transparency.
def flatten_to_rgb(image):
    has_transparency = image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    )

    if has_transparency:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background

    return image.convert("RGB")


def clean_image(image):
    """Resize the opened photo, rotate it upright, and return clean RGB pixels."""
    image.thumbnail((MAX_PHOTO_EDGE, MAX_PHOTO_EDGE))
    ImageOps.exif_transpose(image, in_place=True)
    clean = flatten_to_rgb(image)
    clean.info.clear()
    return clean


def strip_metadata(image_path):
    with Image.open(image_path) as image:
        image = ImageOps.exif_transpose(image)
        image = flatten_to_rgb(image)
        return Image.frombytes(image.mode, image.size, image.tobytes())
