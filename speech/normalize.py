def normalize_text(text):
    text = text.lower()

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
        "रुको": "stop"
    }

    for k, v in hindi_map.items():
        text = text.replace(k.lower(), v)

    return text