"""Double-click runner used by the portable Windows executable."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Callable, TextIO

from .cli import _report
from .compressor import compress_image
from .inputs import discover_inputs, output_directory
from .models import Preset


def executable_directory() -> Path:
    """Return the directory containing the running executable.

    PyInstaller sets ``sys.executable`` to the extracted/frozen executable
    path.  Resolving it rather than consulting the current working directory
    makes a copied EXE safe to launch from any shell or shortcut directory.
    """

    return Path(sys.executable).resolve().parent


def _countdown(sleep: Callable[[float], None], output: TextIO) -> None:
    for seconds in range(5, 0, -1):
        print(f"Closing in {seconds}...", file=output, flush=True)
        sleep(1)


def _summary(
    successes: int,
    failures: int,
    original_bytes: int,
    output_bytes: int,
    output: TextIO,
) -> None:
    savings = (
        (original_bytes - output_bytes) / original_bytes * 100
        if original_bytes
        else 0.0
    )
    print(
        "SUMMARY "
        f"successful: {successes} | failed: {failures} | "
        f"original bytes: {original_bytes} | output bytes: {output_bytes} | "
        f"aggregate savings: {savings:.1f}%",
        file=output,
    )


def run_portable(
    target: Path | None = None,
    *,
    sleep: Callable[[float], None] = time.sleep,
    output: TextIO = sys.stdout,
    processor: Callable = None,
    formatter: Callable = None,
) -> int:
    """Process supported images beside the EXE and return a process status.

    ``target`` is intentionally injectable for tests and source-mode tooling;
    frozen runs omit it and use :func:`executable_directory`.
    """

    successes = 0
    failures = 0
    original_bytes = 0
    output_bytes = 0
    try:
        # Resolve lazily so the historical monkeypatchable ``compress_image``
        # seam and byte-for-byte default console behavior remain intact.
        processor = processor or compress_image
        formatter = formatter or _report
        resolved_target = Path(target).resolve() if target is not None else executable_directory()
        print(f"Resolved target: {resolved_target}", file=output)
        try:
            sources = discover_inputs(resolved_target)
        except ValueError as exc:
            print(f"No supported images found in {resolved_target}: {exc}", file=output)
            _summary(0, 0, 0, 0, output)
            return 1

        if not sources:
            print(f"No supported images found in {resolved_target}", file=output)
            _summary(0, 0, 0, 0, output)
            return 1

        print(f"Supported images: {len(sources)}", file=output)
        destination = output_directory(resolved_target)
        for index, source in enumerate(sources, start=1):
            print(f"[{index}/{len(sources)}] Processing {source.name}", file=output)
            try:
                result = processor(source, destination, Preset.SMALL)
                if not result.metadata_preserved:
                    failures += 1
                    issues = ", ".join(result.metadata_issues) or "unknown issue"
                    print(
                        f"ERROR {source}: metadata verification failed: {issues}",
                        file=output,
                    )
                    continue
                successes += 1
                original_bytes += result.original_bytes
                output_bytes += result.output_bytes
                print(formatter(result), file=output)
            except Exception as exc:
                failures += 1
                print(f"ERROR {source}: {exc}", file=output)

        _summary(successes, failures, original_bytes, output_bytes, output)
        return 1 if failures else 0
    except Exception as exc:
        print(f"ERROR unexpected failure: {exc}", file=output)
        return 1
    finally:
        _countdown(sleep, output)


def main() -> None:
    """Run the portable batch and set its exit code after the countdown."""

    raise SystemExit(run_portable())


if __name__ == "__main__":
    main()
