from __future__ import annotations

from difflib import SequenceMatcher
import re

from interaction.selector import get_next_article_index, get_previous_article_index


ACTION_PHRASES = {
    "stop_speaking": (
        "stop speaking",
        "be quiet",
        "silent",
        "mute",
        "stop voice",
        "stop reading aloud",
    ),
    "stop": ("stop", "exit", "quit", "close"),
    "turn_page": (
        "turn page",
        "next page",
        "change page",
        "new page",
        "flip page",
    ),
    "scan_source": (
        "scan",
        "scan page",
        "scan source",
        "load source",
        "process source",
        "read page",
    ),
    "help": (
        "help",
        "help me",
        "what can you do",
        "commands",
        "options",
    ),
    "read_headlines": (
        "headlines",
        "headline",
        "head lines",
        "read headlines",
        "read head lines",
        "top headlines",
    ),
    "page_summary": (
        "page summary",
        "page overview",
        "overview",
        "top stories",
        "summarize page",
        "summary of page",
    ),
    "speed_up": (
        "faster",
        "fast",
        "speed up",
        "increase speed",
        "speak faster",
        "quicker",
    ),
    "slow_down": (
        "slower",
        "slow",
        "slow down",
        "decrease speed",
        "speak slowly",
    ),
    "pause_reading": (
        "pause",
        "pause reading",
        "wait",
        "hold",
        "hold on",
    ),
    "continue_reading": (
        "continue",
        "continue reading",
        "go on",
        "carry on",
        "more",
        "next part",
        "resume",
        "yes",
        "okay",
    ),
    "repeat_last": (
        "repeat",
        "again",
        "say again",
        "say that again",
        "read again",
        "repeat that",
    ),
    "summarize_article": (
        "summary",
        "summarize",
        "summarise",
        "brief",
        "short version",
        "give summary",
        "give me summary",
    ),
    "next_article": (
        "next article",
        "next news",
        "next story",
        "next one",
    ),
    "previous_article": (
        "previous article",
        "previous news",
        "previous story",
        "back",
        "last one",
    ),
    "read_article": (
        "read",
        "reed",
        "red",
        "open",
        "tell",
        "tell me",
        "article",
        "news",
        "story",
    ),
}

NUMBER_VARIANTS = {
    0: ("one", "first", "won", "once"),
    1: ("two", "second", "too", "to"),
    2: ("three", "third", "tree", "free"),
    3: ("four", "fourth", "for", "fore", "poor", "floor"),
    4: ("five", "fifth", "fife", "hive"),
    5: ("six", "sixth", "sex"),
    6: ("seven", "seventh"),
    7: ("eight", "eighth", "ate"),
    8: ("nine", "ninth"),
    9: ("ten", "tenth"),
}

FILLER_TOKENS = {
    "a",
    "an",
    "and",
    "can",
    "could",
    "for",
    "i",
    "me",
    "my",
    "now",
    "please",
    "the",
    "this",
    "to",
    "you",
}

TARGET_SKIP_TOKENS = set(FILLER_TOKENS)
for phrases in ACTION_PHRASES.values():
    for phrase in phrases:
        TARGET_SKIP_TOKENS.update(re.findall(r"[a-z0-9]+", phrase.lower()))
for variants in NUMBER_VARIANTS.values():
    TARGET_SKIP_TOKENS.update(variants)


def _clean(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _similarity(left: str, right: str) -> float:
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    return SequenceMatcher(None, left, right).ratio()


def _token_similarity(token: str, wanted: str) -> float:
    if token == wanted:
        return 1.0

    score = _similarity(token, wanted)
    if not token or not wanted:
        return score

    if token[0] != wanted[0] and score < 0.95:
        score = min(score, 0.70)

    if len(token) >= 4 and len(wanted) >= 4:
        if token.startswith(wanted) or wanted.startswith(token):
            score = max(score, 0.86)

    if token[0] == wanted[0] and score >= 0.62:
        score = min(1.0, score + 0.06)

    return score


def _best_keyword_score(tokens: list[str], keyword: str) -> float:
    if not tokens:
        return 0.0
    return max(_token_similarity(token, keyword) for token in tokens)


def _best_phrase_score(command: str, tokens: list[str], phrase: str) -> float:
    phrase = _clean(phrase)
    phrase_tokens = _tokens(phrase)
    if not phrase_tokens:
        return 0.0

    if phrase in command:
        return 1.0

    if len(phrase_tokens) == 1:
        return _best_keyword_score(tokens, phrase_tokens[0])

    best = _similarity(command, phrase) * 0.85
    min_size = max(1, len(phrase_tokens) - 1)
    max_size = min(len(tokens), len(phrase_tokens) + 2)

    for size in range(min_size, max_size + 1):
        for start in range(0, len(tokens) - size + 1):
            window = tokens[start : start + size]
            window_text = " ".join(window)
            phrase_match = _similarity(window_text, phrase)
            token_scores = [
                max(_token_similarity(token, phrase_token) for token in window)
                for phrase_token in phrase_tokens
            ]
            coverage = sum(score >= 0.74 for score in token_scores) / len(token_scores)
            average = sum(token_scores) / len(token_scores)
            best = max(best, phrase_match, (average * 0.7) + (coverage * 0.3))

    return best


def _action_score(command: str, tokens: list[str], action: str) -> float:
    phrases = ACTION_PHRASES[action]
    return max(_best_phrase_score(command, tokens, phrase) for phrase in phrases)


def _extract_article_index(command: str, articles: list[dict]) -> int | None:
    if not articles:
        return None

    for match in re.findall(r"\b\d+\b", command):
        value = int(match)
        if 1 <= value <= len(articles):
            return value - 1

    tokens = _tokens(command)
    for index, variants in NUMBER_VARIANTS.items():
        if index >= len(articles):
            continue
        if any(token in variants for token in tokens):
            return index

    best_index = None
    best_score = 0.0
    for index, variants in NUMBER_VARIANTS.items():
        if index >= len(articles):
            continue
        for token in tokens:
            if len(token) < 3:
                continue
            for variant in variants:
                if len(variant) < 3:
                    continue
                score = _token_similarity(token, variant)
                if score > best_score:
                    best_index = index
                    best_score = score

    if best_score >= 0.80:
        return best_index

    return None


def _meaningful_target_tokens(command: str) -> list[str]:
    return [
        token
        for token in _tokens(command)
        if token not in TARGET_SKIP_TOKENS and len(token) >= 3
    ]


def _select_article_by_topic(command: str, articles: list[dict]) -> int | None:
    target_tokens = _meaningful_target_tokens(command)
    if not target_tokens:
        return None

    best_index = None
    best_score = 0.0
    best_hits = 0

    for index, article in enumerate(articles):
        searchable = " ".join(
            [
                article.get("headline", ""),
                article.get("category", ""),
                article.get("summary", ""),
            ]
        )
        article_tokens = set(_tokens(searchable))
        if not article_tokens:
            continue

        hits = 0
        total = 0.0
        for target in target_tokens:
            if target in article_tokens:
                hits += 1
                total += 1.0
                continue

            score = max(
                (
                    _token_similarity(target, article_token)
                    for article_token in article_tokens
                    if len(article_token) >= 3
                ),
                default=0.0,
            )
            if score >= 0.84:
                hits += 1
                total += score

        score = total / len(target_tokens)
        if hits > best_hits or (hits == best_hits and score > best_score):
            best_hits = hits
            best_score = score
            best_index = index

    if best_index is not None and best_hits >= 1 and best_score >= 0.52:
        return best_index

    return None


def _mentions_current(command: str, tokens: list[str]) -> bool:
    return (
        "current article" in command
        or "this article" in command
        or "this one" in command
        or "it" in tokens
    )


def _active_article_index(current_page: dict, articles: list[dict]) -> int | None:
    candidates = [
        current_page.get("active_index"),
        current_page.get("last_read_index"),
    ]
    for candidate in candidates:
        if isinstance(candidate, int) and 0 <= candidate < len(articles):
            return candidate
    if articles:
        return 0
    return None


def _resolve_requested_article(
    command: str,
    tokens: list[str],
    articles: list[dict],
    current_page: dict,
    allow_recent_default: bool = False,
) -> int | None:
    index = _extract_article_index(command, articles)
    if index is not None:
        return index

    topic_index = _select_article_by_topic(command, articles)
    if topic_index is not None:
        return topic_index

    if _mentions_current(command, tokens):
        return _active_article_index(current_page, articles)

    if allow_recent_default:
        last_read = current_page.get("last_read_index")
        if isinstance(last_read, int) and 0 <= last_read < len(articles):
            return last_read

    return None


def _with_confidence(action: str, score: float, **extra):
    return {
        "action": action,
        "confidence": round(score, 3),
        "matched_by": "fuzzy",
        **extra,
    }


def infer_fuzzy_decision(
    user_command: str,
    articles: list[dict],
    current_page: dict,
) -> dict:
    command = _clean(user_command)
    tokens = _tokens(command)
    if not tokens:
        return {"action": "fallback"}

    scores = {
        action: _action_score(command, tokens, action)
        for action in ACTION_PHRASES
    }

    if scores["stop_speaking"] >= 0.78:
        return _with_confidence("stop_speaking", scores["stop_speaking"])

    if scores["turn_page"] >= 0.78:
        return _with_confidence("turn_page", scores["turn_page"])

    if scores["speed_up"] >= 0.78:
        return _with_confidence("speed_up", scores["speed_up"])

    if scores["slow_down"] >= 0.78:
        return _with_confidence("slow_down", scores["slow_down"])

    if scores["pause_reading"] >= 0.72:
        return _with_confidence("pause_reading", scores["pause_reading"])

    if scores["continue_reading"] >= 0.78:
        return _with_confidence("continue_reading", scores["continue_reading"])

    if scores["repeat_last"] >= 0.78:
        return _with_confidence("repeat_last", scores["repeat_last"])

    if scores["help"] >= 0.78:
        return _with_confidence("help", scores["help"])

    if scores["scan_source"] >= 0.80 and len(tokens) <= 4:
        return _with_confidence("scan_source", scores["scan_source"])

    if scores["page_summary"] >= 0.78:
        return _with_confidence("page_summary", scores["page_summary"])

    bare_index = _extract_article_index(command, articles)
    if bare_index is not None and len(tokens) <= 3:
        return _with_confidence("read_article", 0.82, index=bare_index)

    if scores["summarize_article"] >= 0.72:
        index = _resolve_requested_article(
            command,
            tokens,
            articles,
            current_page,
            allow_recent_default=True,
        )
        if index is not None:
            return _with_confidence(
                "summarize_article",
                scores["summarize_article"],
                index=index,
            )
        return _with_confidence("page_summary", scores["summarize_article"])

    if scores["previous_article"] >= 0.78:
        index = get_previous_article_index()
        if index is not None:
            return _with_confidence("read_article", scores["previous_article"], index=index)

    if scores["next_article"] >= 0.78:
        index = get_next_article_index()
        if index is not None:
            return _with_confidence("read_article", scores["next_article"], index=index)

    if scores["read_headlines"] >= 0.72:
        return _with_confidence("read_headlines", scores["read_headlines"])

    if scores["read_article"] >= 0.72:
        index = _resolve_requested_article(command, tokens, articles, current_page)
        if index is not None:
            return _with_confidence("read_article", scores["read_article"], index=index)
        return _with_confidence("read_headlines", scores["read_article"])

    if scores["stop"] >= 0.80 and len(tokens) <= 2:
        return _with_confidence("stop", scores["stop"])

    return {"action": "fallback"}
