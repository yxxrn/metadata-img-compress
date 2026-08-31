from __future__ import annotations

from io import StringIO
from pathlib import Path

import pytest

import imgcompress.portable as portable
from imgcompress.models import CompressionResult, Preset


def _result(source: Path, output: Path, *, original: int = 100, encoded: int = 40, preserved: bool = True):
    return CompressionResult(
        source=source,
        output=output,
        original_bytes=original,
        output_bytes=encoded,
        preset=Preset.SMALL,
        target_status="target",
        metadata_preserved=preserved,
        metadata_issues=() if preserved else ("xmp",),
    )


def _run(monkeypatch: pytest.MonkeyPatch, target: Path, sources: list[Path], compressor, *, sleep=None):
    monkeypatch.setattr(portable, "discover_inputs", lambda path: sources)
    monkeypatch.setattr(portable, "compress_image", compressor)
    stream = StringIO()
    sleeps: list[float] = []
    code = portable.run_portable(
        target,
        sleep=sleep or sleeps.append,
        output=stream,
    )
    return code, stream.getvalue(), sleeps


def test_executable_directory_uses_frozen_executable_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    executable = tmp_path / "portable" / "ImgCompress.exe"
    monkeypatch.setattr(portable.sys, "executable", str(executable))

    assert portable.executable_directory() == executable.parent.resolve()


def test_injected_target_overrides_executable_directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    injected = tmp_path / "target"
    injected.mkdir()
    monkeypatch.setattr(portable, "executable_directory", lambda: tmp_path / "wrong")
    seen: list[Path] = []

    def discover(path: Path):
        seen.append(path)
        raise ValueError("directory contains no supported images")

    monkeypatch.setattr(portable, "discover_inputs", discover)
    sleeps: list[float] = []
    stream = StringIO()

    assert portable.run_portable(injected, sleep=sleeps.append, output=stream) == 1
    assert seen == [injected.resolve()]


def test_empty_folder_reports_condition_and_counts_down_without_delay(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    target = tmp_path / "empty"
    target.mkdir()
    monkeypatch.setattr(portable, "discover_inputs", lambda path: (_ for _ in ()).throw(ValueError("directory contains no supported images")))
    sleeps: list[float] = []
    stream = StringIO()

    code = portable.run_portable(target, sleep=sleeps.append, output=stream)

    text = stream.getvalue()
    assert code == 1
    assert "No supported images" in text
    assert [line for line in text.splitlines() if line.startswith("Closing in ")] == [
        "Closing in 5...",
        "Closing in 4...",
        "Closing in 3...",
        "Closing in 2...",
        "Closing in 1...",
    ]
    assert sleeps == [1, 1, 1, 1, 1]


def test_batch_prints_progress_uses_small_and_aggregates_successes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    target = tmp_path / "photos"
    target.mkdir()
    sources = [target / "a.jpg", target / "b.jpg"]
    calls: list[tuple[Path, Path, Preset]] = []

    def compressor(source: Path, output_dir: Path, preset: Preset):
        calls.append((source, output_dir, preset))
        output = output_dir / f"{source.stem}-compressed-{len(calls)}.jpg"
        return _result(source, output, original=1000, encoded=400 if len(calls) == 1 else 300)

    code, text, sleeps = _run(monkeypatch, target, sources, compressor)

    assert code == 0
    assert "Resolved target: " + str(target.resolve()) in text
    assert "Supported images: 2" in text
    assert "[1/2] Processing a.jpg" in text
    assert "[2/2] Processing b.jpg" in text
    assert "successful: 2" in text
    assert "failed: 0" in text
    assert "original bytes: 2000" in text
    assert "output bytes: 700" in text
    assert "aggregate savings: 65.0%" in text
    assert calls == [
        (sources[0], target.resolve() / "output", Preset.SMALL),
        (sources[1], target.resolve() / "output", Preset.SMALL),
    ]
    assert sleeps == [1, 1, 1, 1, 1]


def test_batch_continues_after_corrupt_file_and_reports_metadata_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    target = tmp_path / "photos"
    target.mkdir()
    bad = target / "bad.jpg"
    good = target / "good.jpg"
    sources = [bad, good]
    calls: list[Path] = []

    def compressor(source: Path, output_dir: Path, preset: Preset):
        calls.append(source)
        if source == bad:
            raise ValueError("cannot identify image file")
        return _result(source, output_dir / "good-compressed.jpg", preserved=False)

    code, text, _ = _run(monkeypatch, target, sources, compressor)

    assert code == 1
    assert calls == sources
    assert "[1/2] Processing bad.jpg" in text
    assert "[2/2] Processing good.jpg" in text
    assert "ERROR " + str(bad) + ": cannot identify image file" in text
    assert "metadata verification failed: xmp" in text
    assert "successful: 0" in text
    assert "failed: 2" in text


def test_unexpected_top_level_exception_is_contained_and_counted_down(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    target = tmp_path / "photos"
    target.mkdir()
    monkeypatch.setattr(portable, "discover_inputs", lambda path: (_ for _ in ()).throw(RuntimeError("boom")))
    sleeps: list[float] = []
    stream = StringIO()

    code = portable.run_portable(target, sleep=sleeps.append, output=stream)

    assert code == 1
    assert "ERROR unexpected failure: boom" in stream.getvalue()
    assert sleeps == [1, 1, 1, 1, 1]


def test_main_raises_exit_code_only_after_runner_returns(monkeypatch: pytest.MonkeyPatch):
    calls: list[str] = []

    def fake_run():
        calls.append("run")
        return 1

    monkeypatch.setattr(portable, "run_portable", fake_run)
    with pytest.raises(SystemExit) as raised:
        portable.main()

    assert calls == ["run"]
    assert raised.value.code == 1
