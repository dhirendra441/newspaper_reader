import pdfplumber

from config import PDF_TEXT_MIN_LENGTH
from ocr.pipeline import run_ocr_pipeline

def extract_text_from_pdf(path: str) -> str:
    text = []

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text.append(page_text)

    return "\n".join(text)


def extract_text_from_pdf_with_fallback(path: str) -> str:
    extracted = extract_text_from_pdf(path)
    if len(extracted.strip()) >= PDF_TEXT_MIN_LENGTH:
        return extracted
    return run_ocr_pipeline(path)
