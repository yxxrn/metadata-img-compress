from io import StringIO
from pathlib import Path

from PIL import Image

import imgcompress.portable_unified as unified


def test_unified_runner_owns_one_provider_and_reports_gps_source(monkeypatch, tmp_path: Path):
    target = tmp_path / "photos"
    target.mkdir()
    source = target / "a.jpg"
    Image.new("RGB", (2, 2)).save(source)
    calls = []

    class FakeProvider:
        def __init__(self):
            calls.append(self)

        def extract(self, image):
            return None

    monkeypatch.setattr(unified, "OCRGPSProvider", FakeProvider)
    output = StringIO()
    code = unified.run_unified(target, sleep=lambda _: None, output=output)
    assert code == 0
    assert len(calls) == 1
    assert "GPS: random" in output.getvalue()
    assert "Closing in 1..." in output.getvalue()
