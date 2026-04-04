def extract_headline_and_article_from_text(text):
    lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 20]

    if not lines:
        return "", ""

    headline = lines[0]
    article = " ".join(lines[1:])

    return headline, article
