from speech.tts import speak
from state.news_state import CURRENT_PAGE
import time

def announce_headlines():
    print("INSIDE announce_headlines")

    articles = CURRENT_PAGE["articles"]

    if not articles:
        speak("No headlines found.")
        return

    speak(f"I found {len(articles)} news headlines.")
    time.sleep(0.5)

    for i, article in enumerate(articles):
        headline = article.get("headline", "No headline")
        print("HEADLINE:", headline)
        speak(f"News {i+1}. {headline}")
        time.sleep(0.5)