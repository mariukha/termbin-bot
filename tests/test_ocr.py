import shutil

import pytest
from PIL import Image, ImageDraw, ImageFont

from termbin_bot.ocr import extract_text

pytestmark = pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract is not installed")


def test_reads_text(tmp_path):
    image = Image.new("RGB", (900, 160), "white")
    font = ImageFont.load_default(size=48)
    ImageDraw.Draw(image).text((30, 45), "file_name = read_config()", "black", font)
    image.save(tmp_path / "code.png")
    assert "read_config" in extract_text(tmp_path / "code.png", "eng")


def test_empty_picture_gives_empty_text(tmp_path):
    Image.new("RGB", (400, 200), "white").save(tmp_path / "blank.png")
    assert extract_text(tmp_path / "blank.png", "eng") == ""
