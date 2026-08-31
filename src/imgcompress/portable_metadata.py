"""Portable entry point for compression with synthetic metadata."""
from __future__ import annotations

from .metadata_compressor import compress_with_metadata
from .portable import run_portable


def _report_metadata(result) -> str:
    categories = ", ".join(result.verified_categories)
    return (
        f"{result.source} -> {result.output} | "
        f"{result.original_bytes} -> {result.output_bytes} bytes | "
        f"saved {(result.original_bytes - result.output_bytes) / result.original_bytes * 100:.1f}% | "
        f"preset: {result.preset.value} | target: {result.target_status} | "
        f"metadata: {result.metadata_mode} | verified: {categories}"
    )


def main() -> None:
    raise SystemExit(run_portable(processor=compress_with_metadata, formatter=_report_metadata))


if __name__ == "__main__":
    main()
