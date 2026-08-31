from pathlib import Path


SUPPORTED_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})


def _path_error(path: Path, reason: str) -> ValueError:
    return ValueError(f"{path}: {reason}")


def discover_inputs(path: Path) -> list[Path]:
    path = Path(path)
    if not path.exists():
        raise _path_error(path, "input does not exist")
    if path.is_file():
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise _path_error(path, "unsupported image extension")
        return [path]
    if not path.is_dir():
        raise _path_error(path, "input is not a file or directory")
    files = sorted(
        (entry for entry in path.iterdir() if entry.is_file() and entry.suffix.lower() in SUPPORTED_EXTENSIONS),
        key=lambda item: item.name.casefold(),
    )
    if not files:
        raise _path_error(path, "directory contains no supported images")
    return files


def output_directory(input_path: Path) -> Path:
    input_path = Path(input_path)
    return (input_path.parent if input_path.is_file() else input_path) / "output"


def next_output_path(source: Path, output_dir: Path) -> Path:
    source = Path(source)
    output_dir = Path(output_dir)
    suffix = source.suffix.lower()
    candidate = output_dir / f"{source.stem}-compressed{suffix}"
    counter = 2
    while candidate.exists():
        candidate = output_dir / f"{source.stem}-compressed-{counter}{suffix}"
        counter += 1
    return candidate
