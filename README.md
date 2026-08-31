# ImgCompress

`ImgCompress.exe` is a portable Windows image tool. Download it from the
[Releases](../../releases) page, copy it beside JPEG, PNG, or WebP files, and
double-click it. It processes files in that folder only, preserves sources,
writes collision-safe results under `output`, and compresses without changing
dimensions or format. The console reports progress and closes after a
five-second countdown.

## Compression and metadata

The default `small` preset targets 400 KiB while retaining the highest quality
that meets the configured policy. Existing readable metadata is preserved and
missing phone, exposure, time, color, software, ICC/DPI, and GPS fields are
supplemented with an internally consistent synthetic profile.

GPS priority is:

1. Existing usable EXIF GPS.
2. Visible labelled watermark coordinates read by bundled OCR.
3. A bounded random location around a curated real city worldwide.

RapidOCR and ONNX Runtime CPU are bundled inside the EXE. OCR, metadata, and
compression run fully offline: there is no model download, hosted API,
address geocoding, or image upload. Exact coordinates are never printed to
the console.

## Install, test, and build from source

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test,build]"
python -m pytest -q
python -m PyInstaller --clean --noconfirm ImgCompress.spec
```

The OCR-enabled EXE is roughly 100 MB and GPS-empty images take longer because
the OCR model must run. Images with existing GPS skip OCR. The binary is
unsigned, so Windows SmartScreen may show an `Unknown publisher` warning.
Choose **More info → Run anyway** only when the checksum matches the
`.sha256` file attached to the same release.

## Python CLI

```powershell
imgcompress foto.jpg
imgcompress "D:\Foto Liburan"
imgcompress foto.jpg --preset high
```

The CLI supports `.jpg`, `.jpeg`, `.png`, and `.webp` case-insensitively.

## Publishing a release

GitHub Actions tests every push and pull request. A version tag builds the
Windows EXE and publishes it with its SHA-256 checksum:

```powershell
git tag -a v1.0.0 -m "Release v1.0.0"
git push origin v1.0.0
```

Licensed under the [MIT License](LICENSE).
