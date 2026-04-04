import pyttsx3
import multiprocessing

is_speaking = False


def tts_process(text):
    engine = pyttsx3.init('sapi5')
    engine.setProperty('rate', 250)
    engine.setProperty('volume', 1.0)
    engine.say(text)
    engine.runAndWait()
    engine.stop()


def speak(text):
    global is_speaking

    if not text:
        return

    print("SPEAK:", text)
    is_speaking = True

    process = multiprocessing.Process(target=tts_process, args=(str(text),))
    process.start()
    process.join()

    is_speaking = False