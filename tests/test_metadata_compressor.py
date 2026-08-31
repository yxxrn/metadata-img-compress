import random
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from imgcompress.metadata_compressor import compress_with_metadata


def test_compress_with_metadata_supports_jpeg_png_and_webp(tmp_path: Path):
    now = datetime(2026, 8, 31, 12, tzinfo=timezone.utc)
    for fmt, suffix in (("JPEG", ".jpg"), ("PNG", ".png"), ("WEBP", ".webp")):
        source = tmp_path / f"source{suffix}"
        Image.new("RGB", (64, 48), "navy").save(source, format=fmt)
        result = compress_with_metadata(source, tmp_path / "output", rng=random.Random(2), now=now)
        assert result.metadata_mode == "supplemented"
        with Image.open(result.output) as output:
            assert output.format == fmt
            assert output.size == (64, 48)
            assert output.getexif().get(305) == "ImgCompressMetadata"

