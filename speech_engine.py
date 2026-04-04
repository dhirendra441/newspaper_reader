import pyaudio
import json
from vosk import Model, KaldiRecognizer

class SpeechEngine:
    def __init__(self, model_path="model"):
        self.model = Model(model_path)
        self.recognizer = KaldiRecognizer(self.model, 16000)

        self.audio = pyaudio.PyAudio()
        self.stream = self.audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=16000,
            input=True,
            frames_per_buffer=8000
        )

        self.stream.start_stream()

    def listen(self):
        """
        Always listens and returns text
        whenever speech is detected.
        """
        while True:
            data = self.stream.read(4000, exception_on_overflow=False)
            if self.recognizer.AcceptWaveform(data):
                result = json.loads(self.recognizer.Result())
                text = result.get("text", "")
                if text.strip():
                    return text.lower()
