from __future__ import annotations

import os
import tempfile
from io import BytesIO
from pathlib import Path

from PIL import Image, PngImagePlugin

from .inputs import next_output_path, output_directory
from .metadata import capture_metadata, encoder_metadata, verify_metadata
from .models import CompressionResult, Preset

TARGET_BYTES = 409_600
UPPER_LIMIT_BYTES = 716_800
NORMAL_MIN_QUALITY = 45
MAX_QUALITY = 95


def _encoding_image(image: Image.Image, format_name: str) -> Image.Image:
    if format_name == "JPEG" and image.mode not in {"1", "L", "RGB", "CMYK"}:
        return image.convert("RGB")
    return image


def _encode(image: Image.Image, format_name: str, metadata: dict[str, object], quality: int | None = None) -> bytes:
    encoding_image = _encoding_image(image, format_name)
    kwargs: dict[str, object] = {"format": format_name}
    kwargs.update(metadata)
    if format_name in {"JPEG", "WEBP"}:
        kwargs["quality"] = quality if quality is not None else 90
        if format_name == "JPEG":
            kwargs["optimize"] = True
    elif format_name == "PNG":
        kwargs["optimize"] = True
        xmp = kwargs.pop("xmp", None)
        if xmp is not None:
            if isinstance(xmp, bytes):
                xmp = xmp.decode("utf-8")
            pnginfo = PngImagePlugin.PngInfo()
            pnginfo.add_itxt("XML:com.adobe.xmp", str(xmp))
            kwargs["pnginfo"] = pnginfo
    stream = BytesIO()
    try:
        encoding_image.save(stream, **kwargs)
    finally:
        if encoding_image is not image:
            encoding_image.close()
    return stream.getvalue()


def _select_bytes(image: Image.Image, format_name: str, preset: Preset, metadata: dict[str, object]) -> tuple[bytes, str]:
    if format_name == "PNG":
        encoded = _encode(image, format_name, metadata)
        return encoded, "met" if len(encoded) <= TARGET_BYTES else "not-guaranteed"

    if preset is Preset.HIGH:
        return _encode(image, format_name, metadata, 90), "not-applicable"
    if preset is Preset.BALANCED:
        return _encode(image, format_name, metadata, 80), "not-applicable"

    # First search the normal range from highest to lowest quality. This is
    # deliberately ordered so the first candidate under the target is the
    # highest quality that meets it.
    normal_candidates: dict[int, bytes] = {}
    for quality in range(MAX_QUALITY, NORMAL_MIN_QUALITY - 1, -1):
        candidate = _encode(image, format_name, metadata, quality)
        normal_candidates[quality] = candidate
        if len(candidate) <= TARGET_BYTES:
            return candidate, "target"

    quality_45_candidate = normal_candidates[NORMAL_MIN_QUALITY]
    if len(quality_45_candidate) <= UPPER_LIMIT_BYTES:
        return quality_45_candidate, "within-limit"

    # Only enter the emergency range when quality 45 itself is too large for
    # the upper bound. Keep the same highest-quality-first selection rule.
    emergency_quality_1 = quality_45_candidate
    for quality in range(NORMAL_MIN_QUALITY - 1, 0, -1):
        candidate = _encode(image, format_name, metadata, quality)
        emergency_quality_1 = candidate
        if len(candidate) <= UPPER_LIMIT_BYTES:
            return candidate, "within-limit"

    # A valid encoding is still useful when unusually large metadata prevents
    # even quality 1 from meeting the upper bound.
    return emergency_quality_1, "best-effort"


def _write_atomically(output: Path, data: bytes) -> None:
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=output.parent, prefix=f".{output.stem}-", suffix=".tmp", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, output)
        temporary = None
    finally:
        if temporary is not None:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


def _verify_output(source: Path, output: Path, source_size: tuple[int, int], source_format: str, metadata) -> tuple[bool, tuple[str, ...]]:
    try:
        with Image.open(output) as check:
            check.verify()
        with Image.open(output) as check:
            if check.size != source_size:
                raise ValueError(f"output dimensions {check.size} do not match source {source_size}")
            if (check.format or "").upper() != source_format:
                raise ValueError(f"output format {check.format} does not match source {source_format}")
            preserved, issues = verify_metadata(metadata, check)
            return preserved, tuple(issues)
    except Exception:
        raise


def compress_image(source: Path, output_dir: Path | None = None, preset: Preset = Preset.SMALL) -> CompressionResult:
    source = Path(source)
    if not isinstance(preset, Preset):
        preset = Preset(str(preset))
    if output_dir is None:
        output_dir = output_directory(source)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with Image.open(source) as image:
        source_format = (image.format or "").upper()
        if source_format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError(f"{source}: unsupported image format {source_format or 'unknown'}")
        source_size = image.size
        source_metadata = capture_metadata(image)
        metadata_kwargs = encoder_metadata(source_metadata, source_format)
        encoded, target_status = _select_bytes(image, source_format, preset, metadata_kwargs)

    output = next_output_path(source, output_dir)
    _write_atomically(output, encoded)
    try:
        metadata_preserved, metadata_issues = _verify_output(source, output, source_size, source_format, source_metadata)
    except Exception:
        # An invalid output must never be reported as a successful compression.
        try:
            output.unlink()
        except FileNotFoundError:
            pass
        raise
    return CompressionResult(
        source=source,
        output=output,
        original_bytes=source.stat().st_size,
        output_bytes=output.stat().st_size,
        preset=preset,
        target_status=target_status,
        metadata_preserved=metadata_preserved,
        metadata_issues=metadata_issues,
    )
