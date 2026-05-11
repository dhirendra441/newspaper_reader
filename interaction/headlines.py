from speech.tts import speak
from state.news_state import CURRENT_PAGE
import time


def announce_headlines(speak_output: bool = True):
    print("INSIDE announce_headlines")

    articles = CURRENT_PAGE["articles"]

    if not articles:
        if speak_output:
            speak("No headlines found.")
        return []

    if speak_output:
        speak(f"I found {len(articles)} news headlines.")
        time.sleep(0.5)

    headlines = []

    for i, article in enumerate(articles):
        headline = article.get("headline", "No headline")
        print("HEADLINE:", headline)
        headlines.append(headline)
        if speak_output:
            speak(f"News {i+1}. {headline}")
            time.sleep(0.5)

    return headlines
