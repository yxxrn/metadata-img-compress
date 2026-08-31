"""Compression workflow which supplements metadata and verifies every output."""
from __future__ import annotations

from datetime import datetime, timezone
import random
import math
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image
from PIL.ExifTags import Base, GPS

from .compressor import _encode, _select_bytes, _write_atomically
from .inputs import next_output_path, output_directory
from .metadata import capture_metadata
from .models import MetadataCompressionResult, Preset
from .global_locations import random_global_location
from .locations import GeneratedLocation
from .synthetic_metadata import build_package, location_from_coordinates, merge_missing, verify_synthetic
from .synthetic_profiles import generate_capture


def _format_metadata(snapshot, package, source_format: str) -> dict[str, object]:
    metadata: dict[str, object] = {"exif": snapshot.exif} if snapshot.exif else {}
    if snapshot.icc_profile:
        metadata["icc_profile"] = snapshot.icc_profile
    if snapshot.dpi and source_format in {"JPEG", "PNG"}:
        metadata["dpi"] = snapshot.dpi
    if snapshot.xmp and source_format in {"JPEG", "PNG", "WEBP"}:
        metadata["xmp"] = snapshot.xmp
    return metadata


def _verify(path: Path, source_size: tuple[int, int], source_format: str, expected: dict[str, object]) -> tuple[str, ...]:
    with Image.open(path) as check:
        check.verify()
    with Image.open(path) as check:
        if check.size != source_size:
            return ("dimensions",)
        if (check.format or "").upper() != source_format:
            return ("format",)
        return tuple(verify_synthetic(check, expected, source_format))


def _fresh_package(size: tuple[int, int], rng: random.Random, now: datetime, location: GeneratedLocation):
    return build_package(generate_capture(rng), location, now, size)


def _dms_decimal(raw: object) -> float:
    try:
        values = list(raw)  # type: ignore[arg-type]
        return float(values[0]) + float(values[1]) / 60 + float(values[2]) / 3600
    except Exception:
        return -1.0


def _existing_location(snapshot) -> GeneratedLocation | None:
    if not snapshot.exif:
        return None
    try:
        exif = Image.Exif()
        exif.load(snapshot.exif)
        gps = exif.get_ifd(int(Base.GPSInfo))
        raw_latitude = gps.get(int(GPS.GPSLatitude))
        raw_longitude = gps.get(int(GPS.GPSLongitude))
        if raw_latitude is None or raw_longitude is None:
            return None
        latitude = _dms_decimal(raw_latitude)
        longitude = _dms_decimal(raw_longitude)
        lat_ref = gps.get(int(GPS.GPSLatitudeRef))
        lon_ref = gps.get(int(GPS.GPSLongitudeRef))
        if isinstance(lat_ref, bytes):
            lat_ref = lat_ref.decode("ascii", "ignore").strip("\x00 ")
        if isinstance(lon_ref, bytes):
            lon_ref = lon_ref.decode("ascii", "ignore").strip("\x00 ")
        if lat_ref == "S":
            latitude = -latitude
        elif lat_ref != "N":
            return None
        if lon_ref == "W":
            longitude = -longitude
        elif lon_ref != "E":
            return None
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return None
        return location_from_coordinates(latitude, longitude, "Existing metadata")
    except Exception:
        return None


def _primary_expected(snapshot, package):
    """Only require synthetic values for fields absent from the source.

    Existing values are separately retained by ``merge_missing``; excluding
    them here prevents a valid preservation path from being mistaken for a
    fallback merely because the source camera used different values.
    """
    expected = dict(package.expected_full)
    if not snapshot.exif:
        return expected
    try:
        exif = Image.Exif()
        exif.load(snapshot.exif)
        scalar = {"Make": Base.Make, "Model": Base.Model, "DateTime": Base.DateTime, "DateTimeOriginal": Base.DateTimeOriginal, "DateTimeDigitized": Base.DateTimeDigitized, "Software": Base.Software, "ExposureTime": Base.ExposureTime, "FNumber": Base.FNumber, "ISOSpeedRatings": Base.ISOSpeedRatings, "FocalLength": Base.FocalLength, "FocalLenIn35mmFilm": 41989, "Orientation": Base.Orientation}
        for name, tag in scalar.items():
            if int(tag) in exif:
                expected.pop(name, None)
        gps = exif.get_ifd(int(Base.GPSInfo)) if int(Base.GPSInfo) in exif else {}
        for name, tag in (("GPSLatitude", GPS.GPSLatitude), ("GPSLatitudeRef", GPS.GPSLatitudeRef), ("GPSLongitude", GPS.GPSLongitude), ("GPSLongitudeRef", GPS.GPSLongitudeRef), ("GPSDateStamp", GPS.GPSDateStamp), ("GPSTimeStamp", GPS.GPSTimeStamp), ("GPSAreaInformation", GPS.GPSAreaInformation)):
            if int(tag) in gps:
                expected.pop(name, None)
    except Exception:
        pass
    return expected


def compress_with_metadata(source: Path, output_dir: Path | None = None, preset: Preset = Preset.SMALL, *, rng: random.Random | None = None, now: datetime | None = None, gps_provider=None, fallback_provider=None, stage=None) -> MetadataCompressionResult:
    source = Path(source)
    if not isinstance(preset, Preset):
        preset = Preset(str(preset))
    rng = rng or random.Random()
    now = now or datetime.now(ZoneInfo("Asia/Jakarta"))
    if now.tzinfo is None:
        raise ValueError("processing time must be timezone-aware")
    output_dir = Path(output_dir) if output_dir is not None else output_directory(source)
    output_dir.mkdir(parents=True, exist_ok=True)

    with Image.open(source) as image:
        source_format = (image.format or "").upper()
        if source_format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError(f"{source}: unsupported image format {source_format or 'unknown'}")
        source_size = image.size
        source_snapshot = capture_metadata(image)
        selected_location = _existing_location(source_snapshot)
        gps_source = "existing" if selected_location is not None else "random"
        if selected_location is None and gps_provider is not None:
            if stage is not None:
                stage("Reading watermark GPS...")
            try:
                parsed = gps_provider.extract(image)
            except Exception:
                parsed = None
            if parsed is not None:
                try:
                    latitude = float(parsed.latitude)
                    longitude = float(parsed.longitude)
                    confidence = float(parsed.confidence)
                    if not (math.isfinite(latitude) and math.isfinite(longitude) and math.isfinite(confidence)):
                        raise ValueError("non-finite OCR coordinates")
                    if confidence < 0.70 or not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
                        raise ValueError("invalid OCR coordinates")
                    selected_location = location_from_coordinates(latitude, longitude)
                    gps_source = "OCR"
                except (AttributeError, TypeError, ValueError):
                    selected_location = None
        if selected_location is None:
            selected_location = (fallback_provider or random_global_location)(rng)
        package = _fresh_package(source_size, rng, now, selected_location)
        primary = merge_missing(source_snapshot, package, source_format)
        candidates = [("supplemented", primary, _primary_expected(source_snapshot, package)), ("randomized-fallback", MetadataSnapshotLike(package.full_exif, package.icc_profile, package.dpi, source_snapshot.xmp), package.expected_full), ("minimum-fallback", MetadataSnapshotLike(package.minimum_exif, package.icc_profile, package.dpi, None), package.expected_minimum)]
        last_issues: tuple[str, ...] = ()
        original_bytes = source.stat().st_size
        for mode, snapshot, expected in candidates:
            try:
                metadata = _format_metadata(snapshot, package, source_format)
                encoded, target_status = _select_bytes(image, source_format, preset, metadata)
            except Exception as exc:
                last_issues = (type(exc).__name__,)
                continue
            output = next_output_path(source, output_dir)
            _write_atomically(output, encoded)
            try:
                issues = _verify(output, source_size, source_format, dict(expected))
            except Exception as exc:
                issues = (type(exc).__name__,)
            if not issues:
                return MetadataCompressionResult(source=source, output=output, original_bytes=original_bytes, output_bytes=output.stat().st_size, preset=preset, target_status=target_status, metadata_preserved=True, metadata_issues=(), metadata_mode=mode, verified_categories=tuple(expected.keys()), gps_source=gps_source)
            last_issues = issues
            try:
                output.unlink()
            except FileNotFoundError:
                pass
    raise ValueError(f"{source}: unable to produce valid metadata output ({', '.join(last_issues) or 'verification'})")


class MetadataSnapshotLike:
    """Small local snapshot to avoid widening the historical metadata API."""
    def __init__(self, exif, icc_profile, dpi, xmp):
        self.exif = exif
        self.icc_profile = icc_profile
        self.dpi = dpi
        self.xmp = xmp
