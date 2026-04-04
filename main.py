from speech.tts import speak, is_speaking
from speech.intent import detect_intent
from ocr.pipeline import run_ocr_pipeline
from nlp.gemini_structurer import structure_newspaper
from interaction.headlines import announce_headlines
from interaction.selector import select_article_from_command
from interaction.reader import read_article_by_index
from speech.normalize import normalize_text
from state.news_state import CURRENT_PAGE, reset_page
from input.pdf_reader import extract_text_from_pdf
from nlp.controller import decide_action
import time

# ===============================
# CONFIG
# ===============================
INPUT_SOURCE = "dense_newspaper.pdf"


# ===============================
# CORE NEWS FLOW
# ===============================
def process_newspaper_if_needed(source: str):
    if CURRENT_PAGE["processed"]:
        return

    speak("Scanning the newspaper.")

    try:
        if source.endswith(".pdf"):
            raw_text = extract_text_from_pdf(source)
        else:
            raw_text = run_ocr_pipeline()

    except Exception as e:
        print("ERROR:", e)
        speak("I could not read the input.")
        return

    data = structure_newspaper(raw_text)

    CURRENT_PAGE["articles"] = data["articles"]
    CURRENT_PAGE["processed"] = True
    CURRENT_PAGE["last_read_index"] = None

    if not CURRENT_PAGE["articles"]:
        speak("I could not find any news articles.")
        return

    print("ANNOUNCING HEADLINES")
    announce_headlines()
    time.sleep(0.5)


def handle_read_command(command: str):
    process_newspaper_if_needed(INPUT_SOURCE)

    index = select_article_from_command(command)

    if index is None:
        speak("Please tell me which news to read.")
        return

    read_article_by_index(index)


def turn_page():
    speak("Turning the page.")
    print("PAGE TURNED (simulated)")
    reset_page()


# ===============================
# MAIN PROGRAM
# ===============================
def main():
    from speech.listener import listen
    speak("I am ready. You can speak anytime.")
    time.sleep(1)

    allowed_words = [
        "read", "news", "first", "second", "third",
        "fourth", "fifth",
        "headlines",
        "stop",
        "summarize",
        "repeat",
        "next",
        "previous"
    ]

    while True:
        # Do not listen while speaking
        if is_speaking:
            time.sleep(0.3)
            continue

        command = listen()
        command = normalize_text(command)
        print("Heard:", command)

        if not command:
            continue

        # Ignore random speech
        if not any(word in command for word in allowed_words):
            print("Ignored noise:", command)
            continue

        # First time newspaper processing
        if not CURRENT_PAGE["processed"]:
            process_newspaper_if_needed(INPUT_SOURCE)
            continue

        # AI decision
        decision = decide_action(command, CURRENT_PAGE["articles"])
        print("AI Decision:", decision)

        action = decision.get("action")

        if action == "read_headlines":
            print("ACTION: READ HEADLINES")
            announce_headlines()

        elif action == "read_article":
            index = decision.get("index")
            print("ACTION: READ ARTICLE", index)
            if index is not None:
                read_article_by_index(index)
            else:
                speak("Please specify which news.")

        elif action == "summarize_article":
            speak("Summary feature not implemented yet.")

        elif action == "stop":
            speak("Alright, stopping.")
            break

        elif action == "fallback":
            speak("Sorry, I did not understand.")

        time.sleep(0.3)


# ===============================
# ENTRY POINT (IMPORTANT FOR WINDOWS)
# ===============================
if __name__ == "__main__":
    main()