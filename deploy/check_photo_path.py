# ============================================================================
# Prologue
# Name:          deploy/check_photo_path.py
# Description:   Req 5g: standalone tool for the hosted photo-path check.
#                Makes a JPEG with GPS tags and a text file renamed to .jpg,
#                then checks the photo downloaded back from the site for
#                leftover EXIF or GPS data.
# Inputs:        python deploy/check_photo_path.py make FOLDER [--from PHOTO]
#                or  python deploy/check_photo_path.py check PHOTO
# Outputs:       make: writes gps_test.jpg and not_a_photo.jpg. check: prints
#                the metadata found. Exit code 0 = clean, 1 = metadata
#                remains, 2 = unreadable.
# Errors/notes:  Exit 2 when a file cannot be read or written. Does not import
#                the app.
# Collaborators: None
# Author:        Jaycob Campos
# Created:       2026-12-05
# Revised:       None
# ============================================================================
"""Requirement 5g: test files and a metadata checker for the hosted photo-path check.

Req 5g is tested by hand on the hosted site after the final deploy: post a JPEG
that has GPS tags, download the photo the site stored, and confirm the GPS data
is gone; then try a text file renamed to .jpg and confirm it is refused. This
script makes the two test files and checks the downloaded photo, so the result
in the Sprint 3 meeting log comes from a tool and not from eyeballing.

Deliberately standalone: it imports only the standard library and Pillow, never
`app`, so it runs on any laptop without the app's environment variables, a
database, or torch. It does not touch the photo pipeline or storage code; the
automated version of the same checks is tests/test_photo_path_integration.py.

Usage:
    python deploy/check_photo_path.py make <folder> [--from <item_photo.jpg>]
        Writes <folder>/gps_test.jpg (a JPEG with GPS tags for KU's Lawrence
        campus and a camera Make/Model) and <folder>/not_a_photo.jpg (plain
        text with a .jpg name). --from uses a real item photo's pixels, so the
        category guess has something to recognize.

    python deploy/check_photo_path.py check <photo.jpg>
        Prints the format, size, and whether any EXIF or GPS data is left.
        Exit code 0 = clean, 1 = GPS or EXIF remains, 2 = unreadable.
"""

import argparse
import sys
from pathlib import Path

from PIL import ExifTags, Image, ImageDraw

EXIT_CLEAN = 0
EXIT_HAS_METADATA = 1
EXIT_UNREADABLE = 2

# About Jayhawk Boulevard on KU's Lawrence campus. A recognizable spot means
# anyone reading `check` output can tell the GPS is the one we planted, not
# something that came from somewhere else.
KU_LATITUDE = 38.9580   # north
KU_LONGITUDE = 95.2470  # west

TEST_SIZE = (800, 600)

NOT_A_PHOTO_TEXT = (
    "Requirement 5g test file. This is plain text renamed to .jpg.\n"
    "The site must refuse it and must not create a post.\n"
)


def _to_degrees_minutes_seconds(value):
    """Return a decimal coordinate as (degrees, minutes, seconds), the way EXIF stores it."""
    degrees = int(value)
    minutes_float = (value - degrees) * 60
    minutes = int(minutes_float)
    seconds = round((minutes_float - minutes) * 60, 2)
    return (float(degrees), float(minutes), seconds)


def _from_degrees_minutes_seconds(parts, reference):
    """Return EXIF (degrees, minutes, seconds) as a signed decimal, or None if malformed.

    South and west are negative. A phone can write odd values here, so anything
    that does not convert is reported as unreadable rather than crashing the check.
    """
    try:
        degrees, minutes, seconds = (float(part) for part in parts)
    except (TypeError, ValueError, ZeroDivisionError):
        return None

    value = degrees + minutes / 60 + seconds / 3600
    if reference in ("S", "W"):
        value = -value
    return round(value, 5)


def _gps_exif():
    """Return an Exif block with GPS tags for KU's campus and a camera Make/Model.

    The Make/Model is there so stripping is visible even if someone only looks
    at the camera fields; the GPS is what Requirement 5g is actually about.
    """
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "FoundIt 5g"
    exif[ExifTags.Base.Model] = "GPS Test Camera"
    exif[ExifTags.Base.Software] = "deploy/check_photo_path.py"
    exif[ExifTags.IFD.GPSInfo] = {
        ExifTags.GPS.GPSVersionID: b"\x02\x03\x00\x00",
        ExifTags.GPS.GPSLatitudeRef: "N",
        ExifTags.GPS.GPSLatitude: _to_degrees_minutes_seconds(KU_LATITUDE),
        ExifTags.GPS.GPSLongitudeRef: "W",
        ExifTags.GPS.GPSLongitude: _to_degrees_minutes_seconds(KU_LONGITUDE),
    }
    return exif


def _drawn_test_image():
    """Return an 800x600 RGB image that is obviously a test file when it shows on the site."""
    image = Image.new("RGB", TEST_SIZE, (0, 81, 186))  # KU blue
    draw = ImageDraw.Draw(image)
    draw.rectangle((60, 60, 740, 540), fill=(232, 0, 13))  # KU red
    draw.ellipse((250, 150, 550, 450), fill=(255, 200, 0))
    draw.text((80, 80), "FoundIt Req 5g GPS test photo", fill="white")
    draw.text((80, 500), f"GPS: {KU_LATITUDE} N, {KU_LONGITUDE} W (KU campus)", fill="white")
    return image


def _item_photo(source):
    """Return the pixels of a real item photo, resized to fit 800x600, as RGB.

    Only the pixels are kept. The GPS this script writes must be the only GPS in
    the file, so a "GPS found" result can never come from the source photo.
    """
    with Image.open(source) as original:
        image = original.convert("RGB")
    image.thumbnail(TEST_SIZE)
    return Image.frombytes(image.mode, image.size, image.tobytes())


def make_test_files(folder, source=None):
    """Write gps_test.jpg and not_a_photo.jpg into folder and return both paths.

    The folder is created if it does not exist. Existing files with the same
    names are overwritten, so running make twice is safe.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    image = _item_photo(source) if source else _drawn_test_image()
    gps_path = folder / "gps_test.jpg"
    image.save(gps_path, format="JPEG", quality=90, exif=_gps_exif())

    text_path = folder / "not_a_photo.jpg"
    text_path.write_text(NOT_A_PHOTO_TEXT, encoding="utf-8")

    return gps_path, text_path


def inspect_photo(path):
    """Return a dict describing a photo's metadata, or None if it cannot be read as an image.

    Keys: format, width, height, bytes, exif_tags (how many top-level EXIF tags),
    gps (the GPS IFD as a dict, empty if none), xmp_has_gps (True if XMP text
    mentions GPS - some phones write location there as well as in EXIF).
    """
    path = Path(path)
    try:
        with Image.open(path) as image:
            image.load()  # full decode, so a truncated download counts as unreadable
            exif = image.getexif()
            gps = dict(exif.get_ifd(ExifTags.IFD.GPSInfo))
            xmp = image.info.get("xmp") or b""
            if isinstance(xmp, str):
                xmp = xmp.encode("utf-8", "ignore")
            return {
                "format": image.format,
                "width": image.width,
                "height": image.height,
                "bytes": path.stat().st_size,
                "exif_tags": len(exif),
                "gps": gps,
                "xmp_has_gps": b"GPS" in xmp,
            }
    except Exception:  # missing file, text renamed .jpg, half-downloaded file...
        return None


def _describe_gps(gps):
    """Return the GPS IFD as 'lat, lon' text, or a fallback if the coordinates are not there."""
    latitude = _from_degrees_minutes_seconds(
        gps.get(ExifTags.GPS.GPSLatitude), gps.get(ExifTags.GPS.GPSLatitudeRef))
    longitude = _from_degrees_minutes_seconds(
        gps.get(ExifTags.GPS.GPSLongitude), gps.get(ExifTags.GPS.GPSLongitudeRef))
    if latitude is None or longitude is None:
        return f"{len(gps)} GPS tag(s), coordinates not readable"
    return f"{latitude}, {longitude}"


def check_photo(path):
    """Print what metadata a photo still has and return the exit code.

    Returns EXIT_CLEAN when there is no EXIF and no GPS, EXIT_HAS_METADATA when
    either remains, and EXIT_UNREADABLE when the file is missing or not an image.
    Any EXIF at all counts as a failure, not only GPS: the pipeline rebuilds the
    image from raw pixels, so a correctly stored photo has none.
    """
    info = inspect_photo(path)
    if info is None:
        print(f"{path}: UNREADABLE - missing, not an image, or damaged.")
        return EXIT_UNREADABLE

    has_gps = bool(info["gps"]) or info["xmp_has_gps"]
    has_exif = info["exif_tags"] > 0

    print(f"File:    {path}")
    print(f"Format:  {info['format']}, {info['width']}x{info['height']}, {info['bytes']} bytes")
    print(f"EXIF:    {'yes, ' + str(info['exif_tags']) + ' tag(s)' if has_exif else 'none'}")
    if info["gps"]:
        print(f"GPS:     YES - {_describe_gps(info['gps'])}")
    elif info["xmp_has_gps"]:
        print("GPS:     YES - in XMP metadata")
    else:
        print("GPS:     none")

    if has_gps or has_exif:
        print("Result:  FAIL - metadata remains.")
        return EXIT_HAS_METADATA

    print("Result:  PASS - no EXIF, no GPS.")
    return EXIT_CLEAN


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Requirement 5g: make test files and check a downloaded photo for GPS/EXIF.")
    commands = parser.add_subparsers(dest="command", required=True)

    make_parser = commands.add_parser("make", help="write gps_test.jpg and not_a_photo.jpg")
    make_parser.add_argument("folder", help="folder to write the two test files into")
    make_parser.add_argument("--from", dest="source",
                             help="real item photo to use for the pixels (optional)")

    check_parser = commands.add_parser("check", help="report EXIF/GPS left in a photo")
    check_parser.add_argument("photo", help="the photo downloaded from the site")

    args = parser.parse_args(argv)

    if args.command == "make":
        try:
            gps_path, text_path = make_test_files(args.folder, args.source)
        except OSError as error:
            # OSError covers both a --from photo that cannot be read and a
            # folder that cannot be written, so the message names both.
            print(f"Could not read the --from photo or write the test files: {error}")
            return EXIT_UNREADABLE
        print(f"Wrote {gps_path} (GPS {KU_LATITUDE} N, {KU_LONGITUDE} W; Make/Model set)")
        print(f"Wrote {text_path} (plain text renamed .jpg)")
        print()

        # Check our own output, so a "clean" result on the site can never be
        # because the test file had no GPS to begin with.
        result = check_photo(gps_path)
        if result != EXIT_HAS_METADATA:
            print("make: gps_test.jpg has no GPS - do not use it for the check.")
            return EXIT_HAS_METADATA
        print("make: OK - gps_test.jpg has GPS, as it should before upload.")
        return EXIT_CLEAN

    return check_photo(args.photo)


if __name__ == "__main__":
    sys.exit(main())
