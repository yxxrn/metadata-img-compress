"""Primary portable runner: compression, metadata supplementation, and OCR."""
from __future__ import annotations

from pathlib import Path
import sys
import time
from typing import Callable, TextIO

from .metadata_compressor import compress_with_metadata
from .global_locations import random_global_location
from .ocr_gps import OCRGPSProvider
from .portable import executable_directory, run_portable


def _report_metadata(result) -> str:
    categories = ", ".join(result.verified_categories)
    return (
        f"{result.source} -> {result.output} | "
        f"{result.original_bytes} -> {result.output_bytes} bytes | "
        f"saved {(result.original_bytes - result.output_bytes) / result.original_bytes * 100:.1f}% | "
        f"preset: {result.preset.value} | target: {result.target_status} | "
        f"metadata: {result.metadata_mode} | GPS: {result.gps_source} | verified: {categories}"
    )


def run_unified(
    target: Path | None = None,
    *,
    sleep: Callable[[float], None] = time.sleep,
    output: TextIO,
    provider=None,
) -> int:
    """Run one batch with one reusable, lazily initialized OCR provider."""
    gps_provider = provider or OCRGPSProvider()
    resolved_target = Path(target) if target is not None else executable_directory()
    def processor(source, destination, preset):
        return compress_with_metadata(
            source,
            destination,
            preset,
            gps_provider=gps_provider,
            fallback_provider=random_global_location,
            stage=lambda message: print(message, file=output, flush=True),
        )

    return run_portable(resolved_target, sleep=sleep, output=output, processor=processor, formatter=_report_metadata)


def main() -> None:
    raise SystemExit(run_unified(output=sys.stdout))


if __name__ == "__main__":
    main()
