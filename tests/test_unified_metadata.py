import random
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from imgcompress.coordinate_parser import ParsedCoordinates
from imgcompress.metadata_compressor import compress_with_metadata


class Provider:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = 0

    def extract(self, image):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def _source(path: Path, gps: bool = False):
    image = Image.new("RGB", (32, 24), "navy")
    if gps:
        from imgcompress.synthetic_metadata import build_package
        from imgcompress.global_locations import random_global_location
        from imgcompress.synthetic_profiles import generate_capture
        exif = build_package(generate_capture(random.Random(3)), random_global_location(random.Random(3)), datetime.now(timezone.utc), image.size).full_exif
        image.save(path, exif=exif)
    else:
        image.save(path)
    image.close()


def test_existing_gps_skips_ocr(tmp_path: Path):
    source = tmp_path / "gps.jpg"
    _source(source, gps=True)
    provider = Provider(ParsedCoordinates(-1.0, 2.0, 0.99))
    result = compress_with_metadata(source, tmp_path / "out", gps_provider=provider, now=datetime(2026, 8, 31, 12, tzinfo=timezone.utc))
    assert result.gps_source == "existing"
    assert provider.calls == 0


def test_ocr_coordinates_are_used_and_stage_has_no_exact_values(tmp_path: Path):
    source = tmp_path / "empty.jpg"
    _source(source)
    provider = Provider(ParsedCoordinates(-6.2, 106.8167, 0.92))
    stages = []
    result = compress_with_metadata(source, tmp_path / "out", gps_provider=provider, stage=stages.append, now=datetime(2026, 8, 31, 12, tzinfo=timezone.utc))
    assert result.gps_source == "OCR"
    assert provider.calls == 1
    assert stages == ["Reading watermark GPS..."]
    assert "-6.200000" not in " ".join(stages)
    with Image.open(result.output) as image:
        gps = image.getexif().get_ifd(34853)
        assert float(gps[2][0]) == 6


def test_ocr_failure_falls_back_to_random_without_failing(tmp_path: Path):
    source = tmp_path / "none.jpg"
    _source(source)
    provider = Provider(error=RuntimeError("OCR unavailable"))
    result = compress_with_metadata(source, tmp_path / "out", gps_provider=provider, rng=random.Random(1))
    assert result.gps_source == "random"
    assert result.metadata_preserved
