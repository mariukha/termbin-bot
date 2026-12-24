import pytesseract
from PIL import Image, ImageEnhance, ImageOps

MIN_WIDTH = 1500
THRESHOLD = 140
SHORT_RESULT = 20


def prepare(image: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Return the image as cleaned-up greyscale and as pure black and white."""
    image = ImageOps.exif_transpose(image).convert("RGB")
    if image.width < MIN_WIDTH:
        scale = MIN_WIDTH / image.width
        image = image.resize((MIN_WIDTH, round(image.height * scale)), Image.LANCZOS)

    grey = ImageOps.autocontrast(image.convert("L"))
    grey = ImageEnhance.Sharpness(grey).enhance(2.0)
    binary = grey.point(lambda value: 255 if value > THRESHOLD else 0)
    return grey, binary


def extract_text(path: str, languages: str) -> str:
    """Read text from a picture. Returns an empty string when there is none."""
    with Image.open(path) as image:
        grey, binary = prepare(image)

    text = pytesseract.image_to_string(binary, lang=languages, config="--psm 6").strip()
    if len(text) >= SHORT_RESULT:
        return text

    # Uneven light can wipe the text out in black and white, so try greyscale too.
    fallback = pytesseract.image_to_string(grey, lang=languages, config="--psm 3").strip()
    return max(text, fallback, key=len)
