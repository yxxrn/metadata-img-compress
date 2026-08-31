# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs, collect_submodules


project_root = Path(SPECPATH)
source_root = project_root / "src"
rapid_datas, rapid_binaries, rapid_hidden = collect_all("rapidocr_onnxruntime")
onnx_binaries = collect_dynamic_libs("onnxruntime")

a = Analysis(
    # The shim supplies package context; it delegates directly to
    # imgcompress.portable_unified.main().
    [str(project_root / "portable_entry.py")],
    pathex=[str(source_root)],
    binaries=rapid_binaries + onnx_binaries,
    datas=rapid_datas,
    hiddenimports=collect_submodules("PIL") + rapid_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Avoid optional ONNX training/quantization stacks (and their scientific
    # dependencies); inference uses only the CPU runtime selected by RapidOCR.
    excludes=["torch", "torchaudio", "tensorflow", "pandas", "scipy", "matplotlib", "pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ImgCompress",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
