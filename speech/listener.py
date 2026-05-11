import pyaudio
import json
import time
from vosk import Model, KaldiRecognizer
from speech.tts import is_currently_speaking

# Load models
model_en = Model("model/vosk-model-en-in-0.5")
model_hi = Model("model/vosk-model-hi-0.22")

recognizer_en = KaldiRecognizer(model_en, 16000)
recognizer_hi = KaldiRecognizer(model_hi, 16000)

audio = pyaudio.PyAudio()

stream = audio.open(
    format=pyaudio.paInt16,
    channels=1,
    rate=16000,
    input=True,
    frames_per_buffer=4000
)

stream.start_stream()


def listen(stop_event=None, timeout_seconds=None):
    global stream
    started_at = time.time()

    while True:
        if stop_event is not None and stop_event.is_set():
            return ""

        if timeout_seconds is not None and (time.time() - started_at) >= timeout_seconds:
            return ""

        # Pause listening while speaking
        if is_currently_speaking():
            time.sleep(0.2)
            continue

        try:
            data = stream.read(2000, exception_on_overflow=False)
        except Exception:
            continue

        # English recognition
        if recognizer_en.AcceptWaveform(data):
            result = json.loads(recognizer_en.Result())
            text = result.get("text", "").strip()

            if text:
                print("EN:", text)
                recognizer_en.Reset()
                recognizer_hi.Reset()
                return text.lower()

        # Hindi recognition
        if recognizer_hi.AcceptWaveform(data):
            result = json.loads(recognizer_hi.Result())
            text = result.get("text", "").strip()

            if text:
                print("HI:", text)
                recognizer_en.Reset()
                recognizer_hi.Reset()
                return text.lower()
