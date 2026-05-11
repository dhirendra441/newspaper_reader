from pathlib import Path
from urllib.parse import urlparse

from config import SUPPORTED_IMAGE_SUFFIXES, SUPPORTED_SOURCE_TYPES
from input.image_reader import extract_text_from_image
from input.pdf_reader import extract_text_from_pdf_with_fallback
from input.web_reader import extract_text_from_url


def infer_source_type(source_value: str) -> str:
    value = source_value.strip()
    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return "url"

    suffix = Path(value).suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if suffix in SUPPORTED_IMAGE_SUFFIXES:
        return "image"
    return "text"


def load_source_text(source_kind: str, source_value: str) -> str:
    if source_kind not in SUPPORTED_SOURCE_TYPES:
        raise ValueError(f"Unsupported source type: {source_kind}")

    value = source_value.strip()
    if not value:
        raise ValueError("Source value is empty.")

    if source_kind == "pdf":
        return extract_text_from_pdf_with_fallback(value)
    if source_kind == "image":
        return extract_text_from_image(value)
    if source_kind == "url":
        return extract_text_from_url(value)
    if source_kind == "text":
        return value

    raise ValueError(f"Unsupported source type: {source_kind}")
