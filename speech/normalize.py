import re


def _replace_word(text: str, old: str, new: str) -> str:
    return re.sub(rf"\b{re.escape(old)}\b", new, text)


def normalize_text(text):
    text = text.lower().strip()
    punctuation = [",", ";", ":", "?", "!", ".", "\n", "\r"]
    for token in punctuation:
        text = text.replace(token, " ")

    hindi_map = {
        # Hindi numbers
        "पहला": "first",
        "दूसरा": "second",
        "तीसरा": "third",
        "चौथा": "fourth",
        "पांच": "five",

        # Hindi transliteration numbers
        "फर्स्ट": "first",
        "सेकंड": "second",
        "थर्ड": "third",
        "फोर्थ": "fourth",
        "फाइव": "five",

        # Commands
        "रीड": "read",
        "पढ़ो": "read",
        "पढ़": "read",
        "खबर": "news",
        "समाचार": "news",
        "हेडलाइंस": "headlines",
        "बंद करो": "stop",
        "रुको": "stop",
        "जारी रखो": "continue",
        "आगे": "next",
        "पिछला": "previous",
        "धीरे": "slower",
        "तेज": "faster",
        "सारांश": "summary",
        "रोक दो": "pause",
        "फिर से": "repeat",
        "मदद": "help",
    }

    for k, v in hindi_map.items():
        text = text.replace(k.lower(), v)

    alias_map = {
        "reed": "read",
        "red": "read",
        "ready": "read",
        "radio": "read",
        "radial": "read",
        "riddle": "read",
        "ride": "read",
        "it": "current article",
        "exercise": "headlines",
        "exercises": "headlines",
        "access": "headlines",
        "lines": "headlines",
        "headline": "headlines",
        "summery": "summary",
        "summary": "summary",
        "summarise": "summarize",
        "seminary": "summary",
        "similarly": "summary",
        "somebody": "summary",
        "give summary": "summary",
        "give a summary": "summary",
        "give me summary": "summary",
        "give me a summary": "summary",
        "open": "read",
        "tell": "read",
        "tell me": "read",
        "won": "one",
        "too": "two",
        "to": "two",
        "tree": "three",
        "free": "three",
        "for": "four",
        "fore": "four",
        "poor": "four",
        "floor": "four",
        "fife": "five",
        "hive": "five",
        "go on": "continue",
        "carry on": "continue",
        "read more": "continue",
        "next part": "continue",
        "keep reading": "continue",
        "hold on": "pause",
        "wait": "pause",
        "pause reading": "pause",
        "start again": "repeat",
        "say that again": "repeat",
        "read again": "repeat",
        "slow down": "slower",
        "speed up": "faster",
        "page overview": "page summary",
        "page summary": "page summary",
        "what can you do": "help",
        "help me": "help",
        "this article": "current article",
        "this one": "current article",
    }

    for old, new in alias_map.items():
        text = _replace_word(text, old, new)

    return " ".join(text.split())
