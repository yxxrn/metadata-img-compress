from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from collections.abc import Mapping
from typing import Literal


class Preset(str, Enum):
    HIGH = "high"
    BALANCED = "balanced"
    SMALL = "small"


@dataclass(frozen=True)
class MetadataSnapshot:
    exif: bytes | None = None
    icc_profile: bytes | None = None
    dpi: tuple[float, float] | None = None
    xmp: bytes | str | None = None
    tags: Mapping[str, object] | None = None


@dataclass(frozen=True)
class CompressionResult:
    source: Path
    output: Path
    original_bytes: int
    output_bytes: int
    preset: Preset
    target_status: str
    metadata_preserved: bool
    metadata_issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class MetadataCompressionResult(CompressionResult):
    metadata_mode: str = "supplemented"
    verified_categories: tuple[str, ...] = ()
    gps_source: Literal["existing", "OCR", "random"] = "random"
