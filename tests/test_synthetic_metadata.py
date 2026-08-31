import io
import random
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from PIL import Image
from PIL.ExifTags import Base, GPS

from imgcompress.models import MetadataSnapshot
from imgcompress.global_locations import random_global_location
from imgcompress.synthetic_metadata import build_package, merge_missing, verify_synthetic
from imgcompress.synthetic_profiles import generate_capture


def test_package_round_trips_semantic_exif_and_gps():
    now = datetime(2026, 8, 31, 12, 34, 56, tzinfo=timezone.utc)
    package = build_package(generate_capture(random.Random(4)), random_global_location(random.Random(5)), now, (120, 80))
    stream = io.BytesIO()
    Image.new("RGB", (120, 80)).save(stream, format="JPEG", exif=package.full_exif, icc_profile=package.icc_profile)
    stream.seek(0)
    with Image.open(stream) as image:
        assert not verify_synthetic(image, package.expected_full, "JPEG")
        assert image.getexif().get(Base.Software) == "ImgCompressMetadata"


def test_merge_missing_keeps_existing_make_and_model():
    now = datetime(2026, 8, 31, 12, tzinfo=timezone.utc)
    package = build_package(generate_capture(random.Random(1)), random_global_location(random.Random(1)), now)
    source = Image.Exif()
    source[Base.Make] = "Original"
    source[Base.Model] = "Camera"
    merged = merge_missing(MetadataSnapshot(exif=source.tobytes()), package, "JPEG")
    exif = Image.Exif()
    exif.load(merged.exif)
    assert exif[Base.Make] == "Original"
    assert exif[Base.Model] == "Camera"


def test_processing_instant_uses_jakarta_exif_and_utc_gps_at_rollover():
    instant = datetime(2026, 8, 31, 18, 30, 45, tzinfo=timezone.utc)
    package = build_package(generate_capture(random.Random(8)), random_global_location(random.Random(9)), instant, (120, 80))
    assert package.expected_full["DateTime"] == "2026:09:01 01:30:45"
    assert package.expected_full["DateTimeOriginal"] == "2026:09:01 01:30:45"
    assert package.expected_full["DateTimeDigitized"] == "2026:09:01 01:30:45"
    assert package.expected_full["GPSDateStamp"] == "2026:08:31"
    assert tuple(float(value) for value in package.expected_full["GPSTimeStamp"]) == (18.0, 30.0, 45.0)
    stream = io.BytesIO()
    Image.new("RGB", (120, 80)).save(stream, format="JPEG", exif=package.full_exif)
    stream.seek(0)
    with Image.open(stream) as image:
        exif = image.getexif()
        gps = exif.get_ifd(int(Base.GPSInfo))
        assert exif[int(Base.DateTime)] == "2026:09:01 01:30:45"
        assert gps[int(GPS.GPSDateStamp)] == "2026:08:31"
        assert tuple(float(value) for value in gps[int(GPS.GPSTimeStamp)]) == (18.0, 30.0, 45.0)
