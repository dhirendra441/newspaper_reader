import subprocess
import os
import pdfplumber
from config import IMAGE_PATH, OCR_PDF

def run_ocr_pipeline():
    if not os.path.exists(IMAGE_PATH):
        raise FileNotFoundError(f"Image not found: {IMAGE_PATH}")

    print("DEBUG: Running OCR on", IMAGE_PATH)

    result = subprocess.run(
        [
            "ocrmypdf",
            "--deskew",
            "--optimize", "0",
            IMAGE_PATH,
            OCR_PDF
        ],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print("OCR STDERR:\n", result.stderr)
        raise RuntimeError("OCRmyPDF failed")

    print("DEBUG: OCR PDF created:", OCR_PDF)

    extracted = []

    with pdfplumber.open(OCR_PDF) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                extracted.append(text)

    final_text = "\n".join(extracted)

    if not final_text.strip():
        raise RuntimeError("OCR completed but no text extracted")

    return final_text
