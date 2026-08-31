from pathlib import Path
import re

import pytest

from imgcompress.inputs import discover_inputs, next_output_path, output_directory


def test_case_insensitive_supported_extensions_and_sorted_directory_discovery(tmp_path: Path):
    (tmp_path / "b.JPEG").write_bytes(b"x")
    (tmp_path / "a.PNG").write_bytes(b"x")
    (tmp_path / "ignored.gif").write_bytes(b"x")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "nested.jpg").write_bytes(b"x")

    assert discover_inputs(tmp_path) == [tmp_path / "a.PNG", tmp_path / "b.JPEG"]


def test_single_unsupported_file_is_rejected_with_path(tmp_path: Path):
    path = tmp_path / "photo.gif"
    path.write_bytes(b"x")

    with pytest.raises(ValueError, match="photo.gif"):
        discover_inputs(path)


def test_missing_input_is_rejected_with_path(tmp_path: Path):
    path = tmp_path / "missing.jpg"

    with pytest.raises(ValueError, match="missing.jpg"):
        discover_inputs(path)


def test_empty_directory_is_rejected_with_path(tmp_path: Path):
    with pytest.raises(ValueError, match=re.escape(str(tmp_path))):
        discover_inputs(tmp_path)


def test_output_directory_for_file_and_directory(tmp_path: Path):
    file_path = tmp_path / "photo.jpg"
    file_path.write_bytes(b"x")
    folder = tmp_path / "photos"
    folder.mkdir()

    assert output_directory(file_path) == tmp_path / "output"
    assert output_directory(folder) == folder / "output"


def test_next_output_path_avoids_collisions(tmp_path: Path):
    source = tmp_path / "photo.JPG"
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    (output_dir / "photo-compressed.jpg").write_bytes(b"existing")
    (output_dir / "photo-compressed-2.jpg").write_bytes(b"existing")

    assert next_output_path(source, output_dir) == output_dir / "photo-compressed-3.jpg"
