import os
from pathlib import Path

import pytesseract

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache"
DEFAULT_INPUT_SOURCE = BASE_DIR / "dense_newspaper.pdf"
IMAGE_PATH = BASE_DIR / "page.jpg"
OCR_PDF = BASE_DIR / "page_ocr.pdf"
SUPPORTED_IMAGE_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".tiff",
    ".tif",
    ".webp",
}
SUPPORTED_SOURCE_TYPES = ("pdf", "image", "url", "text")
DEFAULT_WEB_TIMEOUT_SECONDS = 15
PDF_TEXT_MIN_LENGTH = 120
OCR_LANGUAGES = os.getenv("TESSERACT_LANGS", "eng+hin")

_tesseract_cmd = os.getenv(
    "TESSERACT_CMD",
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
)
if Path(_tesseract_cmd).exists():
    pytesseract.pytesseract.tesseract_cmd = _tesseract_cmd
