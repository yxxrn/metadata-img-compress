from io import BytesIO

import pytest
from PIL import Image, TiffImagePlugin


@pytest.fixture
def metadata_image():
    image = Image.new("RGB", (32, 24), (80, 120, 160))
    exif = Image.Exif()
    exif[274] = 6  # Orientation
    exif[305] = "imgcompress-test"
    image.info["dpi"] = (300, 300)
    image.info["icc_profile"] = b"test-icc-profile"
    image.info["xmp"] = b"<x:xmpmeta>test</x:xmpmeta>"
    image.info["exif"] = exif.tobytes()
    return image


def save_and_reopen(image: Image.Image, format_name: str) -> Image.Image:
    stream = BytesIO()
    kwargs = {"format": format_name}
    if "exif" in image.info:
        kwargs["exif"] = image.info["exif"]
    if "icc_profile" in image.info:
        kwargs["icc_profile"] = image.info["icc_profile"]
    if "dpi" in image.info:
        kwargs["dpi"] = image.info["dpi"]
    image.save(stream, **kwargs)
    stream.seek(0)
    return Image.open(stream)
