from pathlib import Path

from PIL import Image, PngImagePlugin

import imgcompress.compressor as compressor
from imgcompress.compressor import compress_image
from imgcompress.models import Preset


def _save(image: Image.Image, path: Path, **kwargs):
    image.save(path, **kwargs)


def test_jpeg_preserves_dimensions_format_and_metadata(tmp_path: Path, metadata_image):
    source = tmp_path / "photo.jpg"
    _save(metadata_image, source, format="JPEG", exif=metadata_image.info["exif"], icc_profile=b"test-icc-profile", dpi=(300, 300))

    result = compress_image(source, tmp_path / "output", Preset.HIGH)

    assert result.output.exists()
    assert result.output.suffix == ".jpg"
    with Image.open(result.output) as output:
        assert output.format == "JPEG"
        assert output.size == metadata_image.size
    assert result.metadata_preserved
    assert result.target_status == "not-applicable"


def test_high_and_balanced_use_expected_jpeg_quality(tmp_path: Path):
    source = tmp_path / "photo.jpg"
    image = Image.new("RGB", (256, 256), (20, 80, 140))
    _save(image, source, format="JPEG", quality=95)

    high = compress_image(source, tmp_path / "high", Preset.HIGH)
    balanced = compress_image(source, tmp_path / "balanced", Preset.BALANCED)

    with Image.open(high.output) as high_image, Image.open(balanced.output) as balanced_image:
        assert high_image.quantization != balanced_image.quantization


def test_png_is_lossless_and_reports_target_honestly(tmp_path: Path):
    source = tmp_path / "image.png"
    image = Image.new("RGBA", (64, 64))
    pixels = image.load()
    for y in range(64):
        for x in range(64):
            pixels[x, y] = (x * 4, y * 4, (x + y) * 2, 255)
    _save(image, source, format="PNG")

    result = compress_image(source, tmp_path / "output", Preset.SMALL)

    with Image.open(result.output) as output:
        assert output.format == "PNG"
        assert output.size == image.size
        assert output.mode == image.mode
        assert list(output.getdata()) == list(image.getdata())
    assert result.target_status == "met"


def test_png_xmp_is_round_tripped_when_exposed_by_pillow(tmp_path: Path):
    source = tmp_path / "metadata.png"
    pnginfo = PngImagePlugin.PngInfo()
    pnginfo.add_itxt("XML:com.adobe.xmp", "<xmp>png</xmp>")
    Image.new("RGB", (24, 24), "purple").save(source, format="PNG", pnginfo=pnginfo)

    result = compress_image(source, tmp_path / "output", Preset.HIGH)

    assert result.metadata_preserved
    with Image.open(result.output) as output:
        assert output.info.get("XML:com.adobe.xmp") == "<xmp>png</xmp>"


def test_webp_preserves_dimensions_and_format(tmp_path: Path):
    source = tmp_path / "image.webp"
    image = Image.new("RGB", (128, 96), (180, 50, 90))
    _save(image, source, format="WEBP", quality=95)

    result = compress_image(source, tmp_path / "output", Preset.BALANCED)

    with Image.open(result.output) as output:
        assert output.format == "WEBP"
        assert output.size == image.size


def test_collision_safe_writes(tmp_path: Path):
    source = tmp_path / "photo.jpg"
    _save(Image.new("RGB", (16, 16), "red"), source, format="JPEG")
    output = tmp_path / "output"
    output.mkdir()
    (output / "photo-compressed.jpg").write_bytes(b"keep")

    result = compress_image(source, output, Preset.HIGH)

    assert result.output.name == "photo-compressed-2.jpg"
    assert (output / "photo-compressed.jpg").read_bytes() == b"keep"


def test_small_preset_records_actual_target_status(tmp_path: Path):
    source = tmp_path / "photo.jpg"
    image = Image.new("RGB", (1024, 1024))
    pixels = image.load()
    for y in range(1024):
        for x in range(1024):
            pixels[x, y] = ((x * 37 + y * 11) % 256, (x * 7 + y * 29) % 256, (x * 13 + y * 3) % 256)
    _save(image, source, format="JPEG", quality=95)

    result = compress_image(source, tmp_path / "output", Preset.SMALL)

    assert result.output_bytes == result.output.stat().st_size
    assert result.output_bytes <= 409_600
    assert result.target_status == "target"


def test_small_search_selects_highest_quality_at_or_below_400_kib(monkeypatch):
    encoded_sizes = {quality: 450_000 + quality for quality in range(95, 45, -1)}
    encoded_sizes[93] = 409_600
    calls: list[int] = []

    def fake_encode(image, format_name, metadata, quality=None):
        calls.append(quality)
        return b"x" * encoded_sizes[quality]

    monkeypatch.setattr(compressor, "_encode", fake_encode)

    encoded, status = compressor._select_bytes(object(), "JPEG", Preset.SMALL, {})

    assert len(encoded) == 409_600
    assert status == "target"
    assert calls == list(range(95, 92, -1))


def test_small_accepts_quality_45_within_700_kib_without_emergency_search(monkeypatch):
    calls: list[int] = []

    def fake_encode(image, format_name, metadata, quality=None):
        calls.append(quality)
        return b"x" * (500_000 if quality == 45 else 800_000)

    monkeypatch.setattr(compressor, "_encode", fake_encode)

    encoded, status = compressor._select_bytes(object(), "JPEG", Preset.SMALL, {})

    assert len(encoded) == 500_000
    assert status == "within-limit"
    assert calls == list(range(95, 44, -1))


def test_small_emergency_search_starts_only_after_quality_45_exceeds_limit(monkeypatch):
    calls: list[int] = []

    def fake_encode(image, format_name, metadata, quality=None):
        calls.append(quality)
        return b"x" * (600_000 if quality == 44 else 800_000)

    monkeypatch.setattr(compressor, "_encode", fake_encode)

    encoded, status = compressor._select_bytes(object(), "JPEG", Preset.SMALL, {})

    assert len(encoded) == 600_000
    assert status == "within-limit"
    assert calls == list(range(95, 43, -1))


def test_small_quality_1_above_limit_is_saved_as_best_effort(monkeypatch):
    calls: list[int] = []

    def fake_encode(image, format_name, metadata, quality=None):
        calls.append(quality)
        return b"x" * (900_000 if quality != 1 else 800_000)

    monkeypatch.setattr(compressor, "_encode", fake_encode)

    encoded, status = compressor._select_bytes(object(), "JPEG", Preset.SMALL, {})

    assert len(encoded) == 800_000
    assert status == "best-effort"
    assert calls == list(range(95, 0, -1))
