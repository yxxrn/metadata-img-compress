from pathlib import Path

from PIL import Image

from imgcompress.cli import run
from imgcompress.models import CompressionResult, Preset


def _jpeg(path: Path, color="steelblue"):
    Image.new("RGB", (96, 64), color).save(path, format="JPEG", quality=92)


def test_cli_uses_small_by_default_and_prints_report(tmp_path: Path, capsys):
    source = tmp_path / "photo.jpg"
    _jpeg(source)

    assert run([str(source)]) == 0
    output = capsys.readouterr().out

    assert "OK" in output
    assert "preset: small" in output
    assert "target:" in output
    assert "metadata: preserved" in output
    assert (tmp_path / "output" / "photo-compressed.jpg").exists()


def test_cli_accepts_each_explicit_preset(tmp_path: Path, capsys):
    for preset in ("high", "balanced", "small"):
        source = tmp_path / f"{preset}.jpg"
        _jpeg(source)

        assert run([str(source), "--preset", preset]) == 0
        assert f"preset: {preset}" in capsys.readouterr().out


def test_cli_processes_only_supported_files_directly_in_directory(tmp_path: Path, capsys):
    _jpeg(tmp_path / "b.jpg")
    _jpeg(tmp_path / "a.JPEG")
    (tmp_path / "ignored.gif").write_bytes(b"not an image")
    nested = tmp_path / "nested"
    nested.mkdir()
    _jpeg(nested / "nested.jpg")

    assert run([str(tmp_path), "--preset", "balanced"]) == 0
    output = capsys.readouterr().out

    assert (tmp_path / "output" / "a-compressed.jpeg").exists()
    assert (tmp_path / "output" / "b-compressed.jpg").exists()
    assert not (tmp_path / "output" / "nested-compressed.jpg").exists()
    assert "a.JPEG" in output and "b.jpg" in output


def test_cli_reports_empty_directory_as_error(tmp_path: Path, capsys):
    assert run([str(tmp_path)]) == 1
    assert "ERROR" in capsys.readouterr().out


def test_cli_continues_after_corrupt_file_and_returns_nonzero(tmp_path: Path, capsys):
    (tmp_path / "bad.jpg").write_bytes(b"not a jpeg")
    _jpeg(tmp_path / "good.jpg", "tomato")

    assert run([str(tmp_path)]) == 1
    output = capsys.readouterr().out

    assert "ERROR" in output and "bad.jpg" in output
    assert "OK" in output and "good.jpg" in output
    assert (tmp_path / "output" / "good-compressed.jpg").exists()


def test_cli_rejects_unsupported_single_file(tmp_path: Path, capsys):
    source = tmp_path / "image.gif"
    source.write_bytes(b"GIF")

    assert run([str(source)]) == 1
    assert "image.gif" in capsys.readouterr().out


def test_cli_reports_all_revised_small_statuses_without_failure(tmp_path: Path, capsys, monkeypatch):
    source = tmp_path / "photo.jpg"
    _jpeg(source)

    def fake_compress(source_path, output_dir, preset):
        status = fake_compress.status
        output = output_dir / "photo-compressed.jpg"
        return CompressionResult(
            source=source_path,
            output=output,
            original_bytes=1_000_000,
            output_bytes=500_000,
            preset=Preset.SMALL,
            target_status=status,
            metadata_preserved=True,
        )

    monkeypatch.setattr("imgcompress.cli.compress_image", fake_compress)
    for status in ("target", "within-limit", "best-effort"):
        fake_compress.status = status
        assert run([str(source)]) == 0
        assert f"target: {status}" in capsys.readouterr().out
