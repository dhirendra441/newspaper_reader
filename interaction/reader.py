from speech.tts import speak
from state.news_state import CURRENT_PAGE
import time


def get_article_by_index(index: int):
    articles = CURRENT_PAGE["articles"]
    if index < 0 or index >= len(articles):
        return None
    return articles[index]


def read_article_by_index(index, speak_output: bool = True):
    print("INSIDE read_article_by_index", index)

    articles = CURRENT_PAGE["articles"]

    if index < 0 or index >= len(articles):
        if speak_output:
            speak("Invalid article number.")
        return None

    article = articles[index]

    headline = article.get("headline", "")
    content = article.get("body", "")

    if speak_output:
        speak(headline)
        time.sleep(0.5)
        speak(content)

    CURRENT_PAGE["last_read_index"] = index
    CURRENT_PAGE["active_index"] = index
    return article


def summarize_article_by_index(index, speak_output: bool = True):
    article = get_article_by_index(index)
    if article is None:
        if speak_output:
            speak("Invalid article number.")
        return None

    summary = article.get("summary") or article.get("body", "")[:240]
    if speak_output:
        speak(summary)

    CURRENT_PAGE["active_index"] = index
    return summary
