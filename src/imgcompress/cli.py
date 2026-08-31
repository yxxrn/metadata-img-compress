from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .compressor import compress_image
from .inputs import discover_inputs, output_directory
from .models import Preset


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="imgcompress",
        description="Compress JPEG, PNG, and WebP images without changing dimensions or source files.",
    )
    parser.add_argument("input", type=Path, help="one image file or a non-recursive directory")
    parser.add_argument(
        "--preset",
        choices=[preset.value for preset in Preset],
        default=Preset.SMALL.value,
        help="compression preset (default: small)",
    )
    return parser


def _format_size(value: int) -> str:
    if value < 1024:
        return f"{value} B"
    if value < 1024 * 1024:
        return f"{value / 1024:.0f} KB"
    return f"{value / (1024 * 1024):.2f} MB"


def _report(result) -> str:
    saved = (result.original_bytes - result.output_bytes) / result.original_bytes * 100 if result.original_bytes else 0.0
    metadata = "preserved" if result.metadata_preserved else "issues: " + ", ".join(result.metadata_issues)
    return (
        f"OK  {result.source} -> {result.output}\n"
        f"{_format_size(result.original_bytes)} -> {_format_size(result.output_bytes)} "
        f"(saved {saved:.1f}%) | preset: {result.preset.value} | "
        f"target: {result.target_status} | metadata: {metadata}"
    )


def run(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        sources = discover_inputs(args.input)
    except ValueError as exc:
        print(f"ERROR {exc}")
        return 1

    preset = Preset(args.preset)
    destination = output_directory(args.input)
    failures = 0
    for source in sources:
        try:
            result = compress_image(source, destination, preset)
            if not result.metadata_preserved:
                failures += 1
                print(
                    f"ERROR {source}: metadata verification failed: "
                    f"{', '.join(result.metadata_issues)}"
                )
                continue
            print(_report(result))
        except Exception as exc:
            failures += 1
            print(f"ERROR {source}: {exc}")
    return 1 if failures else 0


def main() -> None:
    raise SystemExit(run())
