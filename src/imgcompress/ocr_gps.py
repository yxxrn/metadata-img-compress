"""Lazy, local-only RapidOCR adapter for visible watermark coordinates."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
import sys
from typing import Any

import numpy as np
from PIL import Image

from .coordinate_parser import OCRLine, ParsedCoordinates, parse_coordinates


def bundled_model_paths(base: Path | None = None) -> dict[str, Path]:
    """Resolve RapidOCR resources from the package or PyInstaller bundle.

    This function never creates a cache or downloads a model. ``base`` is
    injectable for packaging tests and frozen builds use ``sys._MEIPASS``.
    """
    if base is None:
        base = Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "frozen", False) else None
    if base is None or not str(base):
        try:
            import rapidocr_onnxruntime

            package_root = Path(rapidocr_onnxruntime.__file__).resolve().parent
        except Exception:
            package_root = Path(__file__).resolve().parent
    else:
        base = Path(base).resolve()
        package_root = base / "rapidocr_onnxruntime"
        if not package_root.exists():
            package_root = base
    model_root = package_root / "models"
    return {
        "config": package_root / "config.yaml",
        "det": model_root / "ch_PP-OCRv4_det_infer.onnx",
        "rec": model_root / "ch_PP-OCRv4_rec_infer.onnx",
        "cls": model_root / "ch_ppocr_mobile_v2.0_cls_infer.onnx",
    }


def _default_engine_factory() -> object:
    from rapidocr_onnxruntime import RapidOCR

    paths = bundled_model_paths()
    # The package config points at resources next to the installed module;
    # under PyInstaller collect_data_files preserves this same layout.
    return RapidOCR(config_path=str(paths["config"]))


def _result_entries(raw: Any) -> Iterable[Any]:
    if raw is None:
        return ()
    if isinstance(raw, tuple):
        # RapidOCR returns (entries, timing); a fake or alternate adapter may
        # return a one-item tuple containing entries.
        if len(raw) == 2 and isinstance(raw[0], list) and isinstance(raw[1], (list, tuple)):
            raw = raw[0]
        elif len(raw) == 1:
            raw = raw[0]
    if isinstance(raw, Mapping):
        raw = raw.get("results", raw.get("data", ()))
    if isinstance(raw, (list, tuple)):
        return raw
    return ()


def _normalize_lines(raw: Any) -> list[OCRLine]:
    lines: list[OCRLine] = []
    for order, entry in enumerate(_result_entries(raw)):
        text: object | None = None
        confidence: object = 0.0
        if isinstance(entry, Mapping):
            text = entry.get("text") or entry.get("txt")
            confidence = entry.get("score", entry.get("confidence", 0.0))
        elif isinstance(entry, (list, tuple)):
            if len(entry) >= 3 and isinstance(entry[1], str):
                text, confidence = entry[1], entry[2]
            elif len(entry) >= 2 and isinstance(entry[0], str):
                text, confidence = entry[0], entry[1]
        if text is None:
            continue
        try:
            score = float(confidence)
        except (TypeError, ValueError):
            continue
        if str(text).strip():
            lines.append(OCRLine(str(text), score, order))
    return lines


class OCRGPSProvider:
    """A reusable OCR provider whose engine is initialized only on demand."""

    def __init__(self, engine_factory: Callable[[], object] | None = None, max_dimension: int = 1600):
        if max_dimension < 1:
            raise ValueError("max_dimension must be positive")
        self._engine_factory = engine_factory or _default_engine_factory
        self.max_dimension = max_dimension
        self._engine: object | None = None
        self._initialized = False

    def _get_engine(self) -> object:
        if not self._initialized:
            self._initialized = True
            self._engine = self._engine_factory()
        if self._engine is None:
            raise RuntimeError("OCR engine unavailable")
        return self._engine

    def extract(self, image: Image.Image) -> ParsedCoordinates | None:
        try:
            prepared = image.convert("RGB")
            width, height = prepared.size
            scale = min(1.0, self.max_dimension / max(width, height))
            if scale < 1.0:
                prepared = prepared.resize((max(1, round(width * scale)), max(1, round(height * scale))), Image.Resampling.LANCZOS)
            array = np.asarray(prepared)
            raw = self._get_engine()(array)
            return parse_coordinates(_normalize_lines(raw))
        except Exception:
            # OCR is advisory; metadata compression must continue via random
            # global GPS fallback when a model or inference fails.
            return None
        finally:
            try:
                prepared.close()  # type: ignore[has-type]
            except Exception:
                pass
