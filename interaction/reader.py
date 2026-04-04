from speech.tts import speak
from state.news_state import CURRENT_PAGE
import time

def read_article_by_index(index):
    print("INSIDE read_article_by_index", index)

    articles = CURRENT_PAGE["articles"]

    if index < 0 or index >= len(articles):
        speak("Invalid article number.")
        return

    article = articles[index]

    headline = article.get("headline", "")
    content = article.get("body", "")

    speak(headline)
    time.sleep(0.5)
    speak(content)

    CURRENT_PAGE["last_read_index"] = index