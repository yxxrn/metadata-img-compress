"""Conservative parsing of complete, labelled OCR GPS pairs."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
from collections.abc import Sequence


@dataclass(frozen=True)
class OCRLine:
    text: str
    confidence: float
    order: int


@dataclass(frozen=True)
class ParsedCoordinates:
    latitude: float
    longitude: float
    confidence: float


_LABEL = re.compile(r"(?i)(?<![a-z])(?P<label>latitude|longitude|lat|lng|long)(?![a-z])")
_NUMBER = re.compile(r"(?P<sign>[+-])?\s*(?P<int>\d{1,3})(?:(?P<decimal>[.,])(?P<frac>\d+))?\s*(?:°)?")
_CARDINAL = re.compile(r"(?i)\s*([NSEW])\b")


def _number_at(text: str, start: int) -> tuple[float, int, str | None] | None:
    match = _NUMBER.match(text, start)
    if not match:
        return None
    raw = (match.group("sign") or "") + match.group("int")
    if match.group("decimal"):
        raw += "." + match.group("frac")
    # A comma is a decimal separator only when followed by digits. The regex
    # intentionally does not accept grouped numbers such as 1,234.
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        return None
    cardinal = None
    suffix = _CARDINAL.match(text, match.end())
    if suffix:
        cardinal = suffix.group(1).upper()
    return value, match.end(), cardinal


def _axis(label: str) -> str:
    return "lat" if label.lower() in {"lat", "latitude"} else "lon"


@dataclass(frozen=True)
class _Value:
    axis: str
    value: float
    confidence: float
    order: int
    label_position: int
    cardinal: str | None


def _extract_values(lines: Sequence[OCRLine]) -> list[_Value]:
    ordered = sorted(lines, key=lambda line: line.order)
    values: list[_Value] = []
    for index, line in enumerate(ordered):
        text = str(line.text or "").replace("＝", "=").replace("：", ":")
        labels = list(_LABEL.finditer(text))
        for label_index, label in enumerate(labels):
            axis = _axis(label.group("label"))
            segment_end = labels[label_index + 1].start() if label_index + 1 < len(labels) else len(text)
            segment = text[label.end() : segment_end]
            # Permit punctuation, spaces, and equals/colon between a label and
            # value, but do not jump over another textual token.
            local_start = 0
            while local_start < len(segment) and segment[local_start] in " \t:=|-":
                # Keep a minus sign for the number; only skip it when another
                # numeric sign follows (the number parser handles the sign).
                if segment[local_start] == "-" and local_start + 1 < len(segment) and segment[local_start + 1].isdigit():
                    break
                local_start += 1
            parsed = _number_at(segment, local_start)
            source_order = line.order
            confidence = float(line.confidence)
            if parsed is None and index + 1 < len(ordered):
                # OCR commonly returns a label and value as neighboring lines.
                next_line = ordered[index + 1]
                if not _LABEL.search(str(next_line.text or "")):
                    parsed = _number_at(str(next_line.text or ""), 0)
                    source_order = next_line.order
                    if parsed is not None:
                        confidence = min(confidence, float(next_line.confidence))
            if parsed is None:
                continue
            number, _, cardinal = parsed
            # A second numeric token without another coordinate label is
            # ambiguous (for example a DMS-like fragment), so reject it.
            if re.search(r"[+-]?\s*\d{1,3}(?:[.,]\d+)?", segment[parsed[1] :]):
                continue
            # A sign and opposite cardinal are ambiguous; a matching cardinal
            # is redundant but harmless. Cardinal-only values are supported.
            if cardinal in {"N", "S"} and axis == "lon":
                continue
            if cardinal in {"E", "W"} and axis == "lat":
                continue
            if cardinal in {"S", "W"}:
                if number < 0:
                    continue
                number = -number
            elif cardinal in {"N", "E"} and number < 0:
                continue
            values.append(_Value(axis, number, confidence, source_order, label.start(), cardinal))
    return values


def parse_coordinates(lines: Sequence[OCRLine], minimum_confidence: float = 0.70) -> ParsedCoordinates | None:
    """Return the highest-confidence complete labelled pair, if valid.

    Confidence is conservatively the lower confidence of the two OCR lines;
    this prevents a high-confidence label paired with an uncertain value from
    being accepted. Coordinates are structurally validated only.
    """
    values = _extract_values(lines)
    latitudes = [value for value in values if value.axis == "lat"]
    longitudes = [value for value in values if value.axis == "lon"]
    candidates: list[ParsedCoordinates] = []
    for latitude in latitudes:
        for longitude in longitudes:
            # Pair values from one OCR line or a small adjacent-line window.
            if abs(latitude.order - longitude.order) > 3:
                continue
            if not -90.0 <= latitude.value <= 90.0 or not -180.0 <= longitude.value <= 180.0:
                continue
            confidence = min(latitude.confidence, longitude.confidence)
            if confidence < minimum_confidence:
                continue
            if not math.isfinite(latitude.value) or not math.isfinite(longitude.value):
                continue
            candidates.append(ParsedCoordinates(latitude.value, longitude.value, confidence))
    if not candidates:
        return None
    return max(candidates, key=lambda candidate: candidate.confidence)
