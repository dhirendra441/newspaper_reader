import html
import re

import requests

from config import DEFAULT_WEB_TIMEOUT_SECONDS

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def _clean_html_text(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", fragment)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _extract_title(document: str) -> str:
    for pattern in (
        r"<meta[^>]+property=[\"']og:title[\"'][^>]+content=[\"'](.*?)[\"']",
        r"<title[^>]*>(.*?)</title>",
        r"<h1[^>]*>(.*?)</h1>",
    ):
        match = re.search(pattern, document, flags=re.IGNORECASE | re.DOTALL)
        if match:
            title = _clean_html_text(match.group(1))
            if title:
                return title
    return ""


def _extract_paragraphs(document: str) -> list[str]:
    working = re.sub(
        r"<(script|style|noscript).*?>.*?</\1>",
        " ",
        document,
        flags=re.IGNORECASE | re.DOTALL,
    )

    article_match = re.search(
        r"<article\b.*?>(.*?)</article>",
        working,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if article_match:
        working = article_match.group(1)

    paragraphs = []
    seen = set()
    for fragment in re.findall(
        r"<p\b.*?>(.*?)</p>",
        working,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        paragraph = _clean_html_text(fragment)
        if len(paragraph) < 40:
            continue
        if paragraph in seen:
            continue
        seen.add(paragraph)
        paragraphs.append(paragraph)

    if paragraphs:
        return paragraphs

    fallback = _clean_html_text(working)
    if fallback:
        return [fallback]
    return []


def extract_text_from_url(url: str) -> str:
    session = requests.Session()
    session.trust_env = False
    response = session.get(
        url,
        timeout=DEFAULT_WEB_TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT},
    )
    response.raise_for_status()

    title = _extract_title(response.text)
    paragraphs = _extract_paragraphs(response.text)

    if not paragraphs:
        raise RuntimeError("The page did not contain readable article text.")

    combined_parts = [part for part in (title, *paragraphs) if part]
    return "\n\n".join(combined_parts)
