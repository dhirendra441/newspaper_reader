import os
import pytesseract

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

IMAGE_PATH = os.path.join(BASE_DIR, "page.jpg")
OCR_PDF = os.path.join(BASE_DIR, "page_ocr.pdf")

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
