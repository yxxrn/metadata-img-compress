from PIL import Image

from imgcompress.coordinate_parser import ParsedCoordinates
from imgcompress.ocr_gps import OCRGPSProvider, bundled_model_paths


class FakeEngine:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def __call__(self, image):
        self.calls.append(image)
        return self.result


def test_provider_is_lazy_reused_and_normalizes_results():
    engine = FakeEngine(([[[0, 0], [1, 0], [1, 1], [0, 1]], "Lat: -7.5", 0.91], [[0, 0]]))
    created = []
    provider = OCRGPSProvider(engine_factory=lambda: (created.append(engine) or engine), max_dimension=1600)
    assert created == []
    with Image.new("RGBA", (3200, 800), "white") as image:
        first = provider.extract(image)
        second = provider.extract(image)
    assert len(created) == 1
    assert len(engine.calls) == 2
    assert engine.calls[0].shape == (400, 1600, 3)
    assert first is None and second is None


def test_provider_delegates_parser_and_handles_engine_errors(monkeypatch):
    engine = FakeEngine(([[[0, 0], [1, 0], [1, 1], [0, 1]], "Lat: -7.5 Long: 112.4", 0.91],))
    expected = ParsedCoordinates(-7.5, 112.4, 0.91)
    monkeypatch.setattr("imgcompress.ocr_gps.parse_coordinates", lambda lines: expected)
    provider = OCRGPSProvider(engine_factory=lambda: engine)
    assert provider.extract(Image.new("RGB", (4, 4))) == expected

    broken = OCRGPSProvider(engine_factory=lambda: (_ for _ in ()).throw(RuntimeError("offline model")))
    assert broken.extract(Image.new("RGB", (4, 4))) is None


def test_bundled_model_paths_are_local_and_complete():
    paths = bundled_model_paths()
    assert {"config", "det", "rec", "cls"} <= set(paths)
    assert all(path.is_absolute() for path in paths.values())
