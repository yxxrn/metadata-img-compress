"""Construction, merging, and semantic verification of synthetic EXIF."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from fractions import Fraction
from typing import Any
from zoneinfo import ZoneInfo

from PIL import Image, ImageCms
from PIL.TiffImagePlugin import IFDRational
from PIL.ExifTags import Base, GPS

from .models import MetadataSnapshot
from .locations import GeneratedLocation, LocationAnchor
from .synthetic_profiles import SyntheticCapture

SOFTWARE = "ImgCompressMetadata"
_FOCAL_35 = 41989
PRODUCT_ZONE = ZoneInfo("Asia/Jakarta")


def location_from_coordinates(latitude: float, longitude: float, name: str = "OCR watermark") -> GeneratedLocation:
    """Wrap an accepted coordinate in the explicit-location metadata API."""
    anchor = LocationAnchor(name, "ocr", float(latitude), float(longitude), 0.0)
    return GeneratedLocation(anchor, float(latitude), float(longitude))


def _as_rational(value: object) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, tuple) and len(value) == 2:
        return Fraction(int(value[0]), int(value[1]))
    return Fraction(value)  # type: ignore[arg-type]


def _dms(value: float) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]]:
    value = abs(value)
    degrees = int(value)
    minutes_float = (value - degrees) * 60
    minutes = int(minutes_float)
    seconds = Fraction((minutes_float - minutes) * 60).limit_denominator(100_000)
    return (IFDRational(degrees, 1), IFDRational(minutes, 1), IFDRational(seconds.numerator, seconds.denominator))  # type: ignore[return-value]


def _timestamp(now: datetime) -> str:
    if now.tzinfo is None:
        raise ValueError("processing time must be timezone-aware")
    return now.astimezone(PRODUCT_ZONE).strftime("%Y:%m:%d %H:%M:%S")


def _gps_time(now: datetime) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]]:
    utc = now.astimezone(ZoneInfo("UTC"))
    return (IFDRational(utc.hour, 1), IFDRational(utc.minute, 1), IFDRational(utc.second, 1))  # type: ignore[return-value]


def _icc() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _tag_values(capture: SyntheticCapture, location: GeneratedLocation, now: datetime, dimensions: tuple[int, int]) -> dict[str, object]:
    stamp = _timestamp(now)
    utc = now.astimezone(ZoneInfo("UTC"))
    return {
        "Make": capture.make,
        "Model": capture.model,
        "DateTime": stamp,
        "DateTimeOriginal": stamp,
        "DateTimeDigitized": stamp,
        "ImageWidth": dimensions[0],
        "ImageLength": dimensions[1],
        "Orientation": 1,
        "Software": SOFTWARE,
        "ExposureTime": capture.exposure_time,
        "FNumber": Fraction(str(capture.aperture)),
        "ISOSpeedRatings": capture.iso,
        "FocalLength": Fraction(str(capture.focal_length)),
        "FocalLenIn35mmFilm": capture.focal_35mm,
        "ExposureProgram": capture.exposure_program,
        "ExposureMode": capture.exposure_mode,
        "MeteringMode": capture.metering_mode,
        "Flash": capture.flash,
        "WhiteBalance": capture.white_balance,
        "LightSource": capture.light_source,
        "SensingMethod": capture.sensing_method,
        "SceneType": capture.scene_type,
        "SceneCaptureType": capture.scene_capture_type,
        "GPSLatitude": location.latitude,
        "GPSLatitudeRef": "N" if location.latitude >= 0 else "S",
        "GPSLongitude": location.longitude,
        "GPSLongitudeRef": "E" if location.longitude >= 0 else "W",
        "GPSAltitudeRef": 0,
        "GPSDateStamp": utc.strftime("%Y:%m:%d"),
        "GPSTimeStamp": _gps_time(now),
        "GPSAreaInformation": location.name,
    }


def _encode_exif(values: Mapping[str, object], *, minimum: bool = False) -> bytes:
    exif = Image.Exif()
    gps: dict[int, object] = {}
    tag_map: dict[str, int] = {
        "Make": int(Base.Make), "Model": int(Base.Model), "DateTime": int(Base.DateTime),
        "DateTimeOriginal": int(Base.DateTimeOriginal), "DateTimeDigitized": int(Base.DateTimeDigitized),
        "ImageWidth": int(Base.ImageWidth), "ImageLength": int(Base.ImageLength), "Orientation": int(Base.Orientation),
        "Software": int(Base.Software), "ExposureTime": int(Base.ExposureTime), "FNumber": int(Base.FNumber),
        "ISOSpeedRatings": int(Base.ISOSpeedRatings), "FocalLength": int(Base.FocalLength), "FocalLenIn35mmFilm": _FOCAL_35,
        "ExposureProgram": int(Base.ExposureProgram), "ExposureMode": int(Base.ExposureMode), "MeteringMode": int(Base.MeteringMode),
        "Flash": int(Base.Flash), "WhiteBalance": int(Base.WhiteBalance), "LightSource": int(Base.LightSource),
        "SensingMethod": int(Base.SensingMethod), "SceneType": int(Base.SceneType), "SceneCaptureType": int(Base.SceneCaptureType),
    }
    minimum_keys = {"Make", "Model", "DateTime", "DateTimeOriginal", "DateTimeDigitized", "GPSLatitude", "GPSLatitudeRef", "GPSLongitude", "GPSLongitudeRef", "Software"}
    for key, value in values.items():
        if minimum and key not in minimum_keys:
            continue
        if key in tag_map:
            if isinstance(value, Fraction):
                value = IFDRational(value.numerator, value.denominator)
            exif[tag_map[key]] = value
    if not minimum or True:
        gps[int(GPS.GPSLatitude)] = _dms(float(values["GPSLatitude"]))
        gps[int(GPS.GPSLatitudeRef)] = values["GPSLatitudeRef"]
        gps[int(GPS.GPSLongitude)] = _dms(float(values["GPSLongitude"]))
        gps[int(GPS.GPSLongitudeRef)] = values["GPSLongitudeRef"]
        gps[int(GPS.GPSAltitudeRef)] = 0
        if not minimum:
            gps[int(GPS.GPSDateStamp)] = values["GPSDateStamp"]
            gps[int(GPS.GPSTimeStamp)] = values["GPSTimeStamp"]
            gps[int(GPS.GPSAreaInformation)] = values["GPSAreaInformation"]
    exif[int(Base.GPSInfo)] = gps
    return exif.tobytes()


class SyntheticMetadataPackage:
    def __init__(self, full_exif: bytes, minimum_exif: bytes, icc_profile: bytes | None, dpi: tuple[float, float], expected_full: Mapping[str, object], expected_minimum: Mapping[str, object]):
        self.full_exif = full_exif
        self.minimum_exif = minimum_exif
        self.icc_profile = icc_profile
        self.dpi = dpi
        self.expected_full = dict(expected_full)
        self.expected_minimum = dict(expected_minimum)


def build_package(capture: SyntheticCapture, location: GeneratedLocation, now: datetime, dimensions: tuple[int, int] = (1, 1)) -> SyntheticMetadataPackage:
    values = _tag_values(capture, location, now, dimensions)
    minimum = {key: values[key] for key in {"Make", "Model", "DateTime", "DateTimeOriginal", "DateTimeDigitized", "GPSLatitude", "GPSLatitudeRef", "GPSLongitude", "GPSLongitudeRef", "Software"}}
    return SyntheticMetadataPackage(_encode_exif(values), _encode_exif(values, minimum=True), _icc(), (72.0, 72.0), values, minimum)


def _load_exif(data: bytes | None) -> Image.Exif:
    exif = Image.Exif()
    if data:
        try:
            exif.load(data)
        except Exception:
            pass
    return exif


def merge_missing(source: MetadataSnapshot, package: SyntheticMetadataPackage, format_name: str) -> MetadataSnapshot:
    exif = _load_exif(source.exif)
    current_gps = dict(exif.get_ifd(int(Base.GPSInfo))) if exif.get(int(Base.GPSInfo)) else {}
    values = package.expected_full
    tag_map = {
        "Make": int(Base.Make), "Model": int(Base.Model), "DateTime": int(Base.DateTime), "DateTimeOriginal": int(Base.DateTimeOriginal), "DateTimeDigitized": int(Base.DateTimeDigitized), "Software": int(Base.Software),
        "ImageWidth": int(Base.ImageWidth), "ImageLength": int(Base.ImageLength), "Orientation": int(Base.Orientation), "ExposureTime": int(Base.ExposureTime), "FNumber": int(Base.FNumber), "ISOSpeedRatings": int(Base.ISOSpeedRatings), "FocalLength": int(Base.FocalLength), "FocalLenIn35mmFilm": _FOCAL_35, "ExposureProgram": int(Base.ExposureProgram), "ExposureMode": int(Base.ExposureMode), "MeteringMode": int(Base.MeteringMode), "Flash": int(Base.Flash), "WhiteBalance": int(Base.WhiteBalance), "LightSource": int(Base.LightSource), "SensingMethod": int(Base.SensingMethod), "SceneType": int(Base.SceneType), "SceneCaptureType": int(Base.SceneCaptureType),
    }
    for name, tag in tag_map.items():
        if tag not in exif and name in values:
            value = values[name]
            if isinstance(value, Fraction):
                value = IFDRational(value.numerator, value.denominator)
            exif[tag] = value
    gps_values = {int(GPS.GPSLatitude): _dms(float(values["GPSLatitude"])), int(GPS.GPSLatitudeRef): values["GPSLatitudeRef"], int(GPS.GPSLongitude): _dms(float(values["GPSLongitude"])), int(GPS.GPSLongitudeRef): values["GPSLongitudeRef"], int(GPS.GPSAltitudeRef): 0, int(GPS.GPSDateStamp): values["GPSDateStamp"], int(GPS.GPSTimeStamp): values["GPSTimeStamp"], int(GPS.GPSAreaInformation): values["GPSAreaInformation"]}
    for key, value in gps_values.items():
        if key not in current_gps:
            current_gps[key] = value
    exif[int(Base.GPSInfo)] = current_gps
    return MetadataSnapshot(exif=exif.tobytes(), icc_profile=source.icc_profile or package.icc_profile, dpi=source.dpi or package.dpi, xmp=source.xmp)


def _dms_decimal(raw: object) -> float:
    try:
        values = list(raw)  # type: ignore[arg-type]
        return float(values[0]) + float(values[1]) / 60 + float(values[2]) / 3600
    except Exception:
        return -1.0


def verify_synthetic(output: Image.Image, expected: Mapping[str, object], format_name: str) -> list[str]:
    """Return semantic category names that failed, never raw coordinate text."""
    failures: list[str] = []
    try:
        exif = output.getexif()
        gps = exif.get_ifd(int(Base.GPSInfo))
    except Exception:
        return ["exif"]
    scalar = {"Make": int(Base.Make), "Model": int(Base.Model), "DateTime": int(Base.DateTime), "DateTimeOriginal": int(Base.DateTimeOriginal), "DateTimeDigitized": int(Base.DateTimeDigitized), "Software": int(Base.Software), "ImageWidth": int(Base.ImageWidth), "ImageLength": int(Base.ImageLength), "Orientation": int(Base.Orientation), "ExposureTime": int(Base.ExposureTime), "FNumber": int(Base.FNumber), "ISOSpeedRatings": int(Base.ISOSpeedRatings), "FocalLength": int(Base.FocalLength), "FocalLenIn35mmFilm": _FOCAL_35, "ExposureProgram": int(Base.ExposureProgram), "ExposureMode": int(Base.ExposureMode), "MeteringMode": int(Base.MeteringMode), "Flash": int(Base.Flash), "WhiteBalance": int(Base.WhiteBalance), "LightSource": int(Base.LightSource), "SensingMethod": int(Base.SensingMethod), "SceneType": int(Base.SceneType), "SceneCaptureType": int(Base.SceneCaptureType)}
    for name, tag in scalar.items():
        if name in expected:
            actual = exif.get(tag)
            wanted = expected[name]
            try:
                matches = actual == wanted or float(actual) == float(wanted)
            except (TypeError, ValueError):
                matches = actual == wanted
            if not matches:
                failures.append(name)
    for name, tag in (("GPSLatitudeRef", GPS.GPSLatitudeRef), ("GPSLongitudeRef", GPS.GPSLongitudeRef)):
        if name in expected and gps.get(int(tag)) != expected[name]:
            failures.append(name)
    for name, tag in (("GPSLatitude", GPS.GPSLatitude), ("GPSLongitude", GPS.GPSLongitude)):
        if name in expected:
            actual = _dms_decimal(gps.get(int(tag)))
            if name == "GPSLatitude" and gps.get(int(GPS.GPSLatitudeRef)) == "S":
                actual = -actual
            if name == "GPSLongitude" and gps.get(int(GPS.GPSLongitudeRef)) == "W":
                actual = -actual
            if actual == -1.0 or abs(actual - float(expected[name])) > 0.00002:
                failures.append(name)
    if "GPSDateStamp" in expected and gps.get(int(GPS.GPSDateStamp)) != expected["GPSDateStamp"]:
        failures.append("GPSDateStamp")
    if "GPSTimeStamp" in expected and tuple(gps.get(int(GPS.GPSTimeStamp), ())) != tuple(expected["GPSTimeStamp"]):
        failures.append("GPSTimeStamp")
    if "GPSAreaInformation" in expected:
        area = gps.get(int(GPS.GPSAreaInformation))
        if isinstance(area, bytes):
            area = area.rstrip(b"\x00").decode("utf-8", "replace")
        if area != expected["GPSAreaInformation"]:
            failures.append("GPSAreaInformation")
    return failures

