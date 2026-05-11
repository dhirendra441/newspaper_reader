import re

PROMPTS = {
    "scan_ready": [
        "I finished scanning and found {count} articles.",
        "Your page is ready. I picked out {count} articles.",
        "Scanning is complete. I found {count} stories on this page.",
    ],
    "scan_hint": [
        "You can ask for the headlines, a page summary, or the first story.",
        "Say read headlines, summarize the page, or open any article by number.",
        "You can say read the first article, give me a page overview, or start headlines.",
    ],
    "article_intro": [
        "Starting article {number}: {headline}.",
        "Here is article {number}. {headline}.",
        "Opening article {number}. {headline}.",
    ],
    "continue_hint": [
        "Say continue for the next part, summarize this article, or go to the next one.",
        "You can say continue, pause, summarize this, or read the next article.",
        "If you want more, say continue. You can also say repeat that or next article.",
    ],
    "finished_article": [
        "That article is complete. You can ask for a summary, go to the next article, or hear the headlines again.",
        "I have reached the end of that story. Say next article, summarize this, or read headlines.",
        "That was the full article. You can move on, ask for a summary, or explore another story.",
    ],
    "pause": [
        "Pausing here. Say continue when you want me to resume.",
        "Okay, I will hold here. Say continue when you are ready.",
        "Paused. You can say continue, summarize this, or next article.",
    ],
    "resume": [
        "Continuing from where we stopped.",
        "Picking up the article again.",
        "Resuming the story.",
    ],
    "repeat": [
        "I will say that part again.",
        "Repeating the last part now.",
        "Here is that section again.",
    ],
    "page_overview": [
        "Here is the page overview.",
        "Let me give you the page summary.",
        "This is the quick overview of the page.",
    ],
    "help": [
        "You can ask me to scan, read headlines, read an article, continue, pause, summarize, repeat, next article, slower, faster, or turn page.",
        "Try commands like scan the page, read the second article, continue, summarize this, pause, next article, or turn page.",
        "You can control me with commands such as scan, headlines, read first article, continue, repeat, slower, faster, and stop.",
    ],
    "fallback": [
        "I did not catch that clearly. You can say headlines, continue, summarize this, or next article.",
        "I am not sure what you meant. Try saying read headlines, continue, pause, or summarize this.",
        "That command was unclear. You can ask for headlines, a page summary, or a specific article.",
    ],
    "speed_up": [
        "I will speak a little faster now.",
        "Speed increased.",
        "Okay, I have increased my speaking pace.",
    ],
    "slow_down": [
        "I will slow down a little.",
        "Speed reduced.",
        "Okay, I will speak more slowly now.",
    ],
    "stop_speaking": [
        "Stopping the current speech.",
        "Okay, I will stop here.",
        "Speech stopped.",
    ],
}


def build_page_overview(articles: list[dict]) -> str:
    if not articles:
        return "I could not build a page overview because no articles were found."

    highlights = []
    for article in articles[:3]:
        headline = article.get("headline", "Untitled story").strip()
        summary = article.get("summary", "").strip()
        if summary:
            highlights.append(f"{headline}. {summary}")
        else:
            highlights.append(headline)

    if len(articles) > 3:
        highlights.append(
            f"There are {len(articles) - 3} more stories available on this page."
        )

    return " ".join(highlights)


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def split_into_sentences(text: str) -> list[str]:
    cleaned = normalize_whitespace(text)
    if not cleaned:
        return []

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    return [sentence.strip() for sentence in sentences if sentence.strip()]


def chunk_article_for_voice(
    text: str,
    style: str = "guided",
) -> list[str]:
    cleaned = (text or "").replace("\r", "\n")
    paragraphs = [normalize_whitespace(part) for part in cleaned.split("\n") if normalize_whitespace(part)]

    if not paragraphs:
        return []

    if style == "brief":
        max_chars = 650
        max_sentences = 4
    elif style == "balanced":
        max_chars = 480
        max_sentences = 3
    else:
        max_chars = 320
        max_sentences = 2

    chunks: list[str] = []

    for paragraph in paragraphs:
        if len(paragraph) <= max_chars:
            chunks.append(paragraph)
            continue

        sentences = split_into_sentences(paragraph)
        if not sentences:
            chunks.append(paragraph[:max_chars])
            continue

        current: list[str] = []
        current_length = 0
        for sentence in sentences:
            projected_length = current_length + len(sentence) + (1 if current else 0)
            if current and (
                projected_length > max_chars or len(current) >= max_sentences
            ):
                chunks.append(" ".join(current))
                current = [sentence]
                current_length = len(sentence)
            else:
                current.append(sentence)
                current_length = projected_length

        if current:
            chunks.append(" ".join(current))

    return [chunk for chunk in chunks if chunk]
