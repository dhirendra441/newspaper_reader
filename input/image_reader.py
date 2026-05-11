from pathlib import Path

from PIL import Image, ImageOps
import pytesseract

from config import OCR_LANGUAGES


def _prepare_image(image: Image.Image) -> Image.Image:
    grayscale = ImageOps.grayscale(image)
    return ImageOps.autocontrast(grayscale)


def extract_text_from_image(path: str) -> str:
    image_path = Path(path)
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    with Image.open(image_path) as image:
        prepared = _prepare_image(image)
        text = pytesseract.image_to_string(prepared, lang=OCR_LANGUAGES)

    cleaned = text.strip()
    if not cleaned:
        raise RuntimeError("OCR could not detect readable text in the image.")

    return cleaned
