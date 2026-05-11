from pathlib import Path

from PIL import Image, ImageOps
import pypdfium2 as pdfium
import pytesseract

from config import IMAGE_PATH, OCR_LANGUAGES, SUPPORTED_IMAGE_SUFFIXES


def _prepare_image(image: Image.Image) -> Image.Image:
    grayscale = ImageOps.grayscale(image)
    return ImageOps.autocontrast(grayscale)


def _ocr_image(image: Image.Image) -> str:
    prepared = _prepare_image(image)
    return pytesseract.image_to_string(prepared, lang=OCR_LANGUAGES)


def _ocr_pdf_file(pdf_path: Path) -> str:
    extracted = []
    document = pdfium.PdfDocument(str(pdf_path))

    for page_index in range(len(document)):
        page = document[page_index]
        bitmap = page.render(scale=2.2)
        image = bitmap.to_pil()
        text = _ocr_image(image).strip()
        if text:
            extracted.append(text)

    return "\n\n".join(extracted)


def _ocr_image_file(image_path: Path) -> str:
    with Image.open(image_path) as image:
        return _ocr_image(image).strip()


def run_ocr_pipeline(source_path: str | None = None) -> str:
    path = Path(source_path or IMAGE_PATH)
    if not path.exists():
        raise FileNotFoundError(f"Input not found: {path}")

    print("DEBUG: Running OCR on", path)

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        final_text = _ocr_pdf_file(path)
    elif suffix in SUPPORTED_IMAGE_SUFFIXES:
        final_text = _ocr_image_file(path)
    else:
        raise ValueError(f"OCR is not supported for: {suffix or 'unknown type'}")

    if not final_text.strip():
        raise RuntimeError("OCR completed but no text was extracted")

    return final_text
