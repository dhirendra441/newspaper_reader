from state.news_state import CURRENT_PAGE
import re

WORD_NUMBERS = {
    "one": 0, "first": 0,
    "two": 1, "second": 1,
    "three": 2, "third": 2,
    "four": 3, "fourth": 3,
    "five": 4, "fifth": 4,
    "six": 5, "sixth": 5,
    "seven": 6, "seventh": 6,
    "eight": 7, "eighth": 7,
    "nine": 8, "ninth": 8,
    "ten": 9, "tenth": 9,
}

COMMAND_WORDS = {
    "a",
    "an",
    "article",
    "current",
    "headline",
    "headlines",
    "news",
    "open",
    "read",
    "story",
    "the",
    "this",
}


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def get_next_article_index():
    articles = CURRENT_PAGE["articles"]
    last = CURRENT_PAGE["last_read_index"]
    if last is None:
        return 0 if articles else None
    if last + 1 < len(articles):
        return last + 1
    return None


def get_previous_article_index():
    articles = CURRENT_PAGE["articles"]
    last = CURRENT_PAGE["last_read_index"]
    if last is None:
        return 0 if articles else None
    if last - 1 >= 0:
        return last - 1
    return None


def select_article_from_command(command: str):
    articles = CURRENT_PAGE["articles"]
    normalized_command = command.lower()

    for word, index in WORD_NUMBERS.items():
        if re.search(rf"\b{re.escape(word)}\b", normalized_command):
            if index < len(articles):
                return index

    # Number-based selection ("1", "2", etc.)
    for i, article in enumerate(articles):
        if re.search(rf"\b{i + 1}\b", normalized_command):
            return i

    for i, article in enumerate(articles):
        headline = article.get("headline", "").lower()
        if headline and headline in normalized_command:
            return i

    command_tokens = _tokens(normalized_command) - COMMAND_WORDS - set(WORD_NUMBERS)
    best_index = None
    best_hits = 0
    best_score = 0
    if command_tokens:
        for i, article in enumerate(articles):
            searchable_tokens = _tokens(
                " ".join(
                    [
                        article.get("headline", ""),
                        article.get("category", ""),
                        article.get("summary", ""),
                    ]
                )
            )
            hits = command_tokens & searchable_tokens
            if not hits:
                continue
            headline_hits = hits & _tokens(article.get("headline", ""))
            score = len(hits) + len(headline_hits)
            if len(hits) > best_hits or (len(hits) == best_hits and score > best_score):
                best_index = i
                best_hits = len(hits)
                best_score = score

    if best_index is not None:
        return best_index

    # Topic-based selection (category)
    for i, article in enumerate(articles):
        category = article.get("category", "").lower().strip()
        if category and category in normalized_command:
            return i

    # Sequential read ("next")
    if "next" in normalized_command:
        return get_next_article_index()

    if "previous" in normalized_command or "back" in normalized_command:
        return get_previous_article_index()

    return None
