from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from PIL import Image

from .models import MetadataSnapshot


def _nonempty_bytes(value: object) -> bytes | str | None:
    if value is None or value == b"" or value == "":
        return None
    return value if isinstance(value, (bytes, str)) else None


def capture_metadata(image: Image.Image) -> MetadataSnapshot:
    exif: bytes | None = None
    info_exif = image.info.get("exif")
    if isinstance(info_exif, bytes) and info_exif:
        exif = info_exif
    else:
        try:
            exif_object = image.getexif()
            encoded = exif_object.tobytes() if exif_object else b""
        except Exception:
            encoded = b""
        if encoded:
            exif = encoded

    icc_profile = image.info.get("icc_profile")
    if not isinstance(icc_profile, bytes) or not icc_profile:
        icc_profile = None

    dpi_value = image.info.get("dpi")
    dpi: tuple[float, float] | None = None
    if isinstance(dpi_value, (tuple, list)) and len(dpi_value) == 2:
        try:
            dpi = (float(dpi_value[0]), float(dpi_value[1]))
        except (TypeError, ValueError):
            dpi = None

    xmp = _nonempty_bytes(image.info.get("xmp"))
    if xmp is None:
        xmp = _nonempty_bytes(image.info.get("XML:com.adobe.xmp"))
    return MetadataSnapshot(exif=exif, icc_profile=icc_profile, dpi=dpi, xmp=xmp)


def encoder_metadata(snapshot: MetadataSnapshot, format_name: str) -> dict[str, object]:
    format_name = format_name.upper()
    kwargs: dict[str, object] = {}
    if snapshot.exif is not None:
        kwargs["exif"] = snapshot.exif
    if snapshot.icc_profile is not None:
        kwargs["icc_profile"] = snapshot.icc_profile
    if snapshot.dpi is not None and format_name in {"JPEG", "PNG"}:
        kwargs["dpi"] = snapshot.dpi
    if snapshot.xmp is not None and format_name in {"JPEG", "PNG", "WEBP"}:
        kwargs["xmp"] = snapshot.xmp
    return kwargs


def _exif_mapping(image: Image.Image) -> Mapping[int, Any] | None:
    try:
        exif = image.getexif()
        return dict(exif) if exif else None
    except Exception:
        return None


def _metadata_value(image: Image.Image, key: str) -> object | None:
    value = image.info.get(key)
    if value is None and key == "xmp":
        value = image.info.get("XML:com.adobe.xmp")
    return value


def _xmp_bytes(value: object) -> bytes | None:
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8")
    return None


def verify_metadata(source: MetadataSnapshot, output: Image.Image) -> tuple[bool, list[str]]:
    issues: list[str] = []
    if source.exif is not None:
        try:
            source_image = Image.new("RGB", (1, 1))
            source_image.info["exif"] = source.exif
            source_tags = _exif_mapping(source_image)
        finally:
            source_image.close()
        output_tags = _exif_mapping(output)
        if source_tags is None or output_tags is None or source_tags != output_tags:
            issues.append("exif")

    if source.icc_profile is not None:
        if _metadata_value(output, "icc_profile") != source.icc_profile:
            issues.append("icc_profile")

    if source.dpi is not None:
        value = _metadata_value(output, "dpi")
        try:
            output_dpi = (float(value[0]), float(value[1]))  # type: ignore[index]
            if any(abs(a - b) > 0.6 for a, b in zip(source.dpi, output_dpi)):
                raise ValueError
        except (TypeError, ValueError, IndexError, KeyError):
            issues.append("dpi")

    if source.xmp is not None and _xmp_bytes(_metadata_value(output, "xmp")) != _xmp_bytes(source.xmp):
        issues.append("xmp")

    return not issues, issues
