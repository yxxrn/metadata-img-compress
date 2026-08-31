from io import BytesIO

from PIL import Image

from imgcompress.metadata import capture_metadata, encoder_metadata, verify_metadata
from imgcompress.models import MetadataSnapshot


def test_capture_reads_exif_icc_dpi_and_xmp(metadata_image):
    snapshot = capture_metadata(metadata_image)

    assert snapshot.exif
    assert snapshot.icc_profile == b"test-icc-profile"
    assert snapshot.dpi == (300.0, 300.0)
    assert snapshot.xmp == b"<x:xmpmeta>test</x:xmpmeta>"


def test_encoder_metadata_is_format_aware():
    snapshot = MetadataSnapshot(b"exif", b"icc", (72.0, 72.0), b"xmp")

    jpeg = encoder_metadata(snapshot, "JPEG")
    png = encoder_metadata(snapshot, "PNG")
    webp = encoder_metadata(snapshot, "WEBP")

    assert jpeg == {"exif": b"exif", "icc_profile": b"icc", "dpi": (72.0, 72.0), "xmp": b"xmp"}
    assert png == {"exif": b"exif", "icc_profile": b"icc", "dpi": (72.0, 72.0), "xmp": b"xmp"}
    assert webp == {"exif": b"exif", "icc_profile": b"icc", "xmp": b"xmp"}


def test_verify_accepts_matching_supported_metadata(metadata_image):
    source = capture_metadata(metadata_image)
    output = Image.new("RGB", metadata_image.size, (80, 120, 160))
    output.info.update(metadata_image.info)

    assert verify_metadata(source, output) == (True, [])


def test_verify_reports_missing_metadata():
    source = MetadataSnapshot(b"exif", b"icc", (300.0, 300.0), b"xmp")
    output = Image.new("RGB", (10, 10))

    preserved, issues = verify_metadata(source, output)

    assert not preserved
    assert {"exif", "icc_profile", "dpi", "xmp"} <= set(issues)


def test_verify_does_not_require_categories_absent_from_source():
    source = MetadataSnapshot()
    output = Image.new("RGB", (10, 10))

    assert verify_metadata(source, output) == (True, [])
