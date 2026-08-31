from io import StringIO
from pathlib import Path

from imgcompress.models import MetadataCompressionResult, Preset
from imgcompress.portable import run_portable
from PIL import Image


def test_portable_processor_seam_reports_metadata_without_coordinates(tmp_path: Path):
    target = tmp_path / "photos"
    target.mkdir()
    source = target / "a.jpg"
    Image.new("RGB", (2, 2)).save(source)
    result = MetadataCompressionResult(source, target / "output" / "a-compressed.jpg", 100, 50, Preset.SMALL, "target", True, (), "minimum-fallback", ("Make", "Model"))
    output = StringIO()
    code = run_portable(target, processor=lambda *_: result, formatter=lambda item: f"metadata: {item.metadata_mode} | verified: {', '.join(item.verified_categories)}", sleep=lambda _: None, output=output)
    assert code == 0
    assert "metadata: minimum-fallback" in output.getvalue()
    assert "latitude" not in output.getvalue().lower()
