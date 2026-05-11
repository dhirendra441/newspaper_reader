# AI Newspaper Assistant

An intelligent newspaper reading assistant that processes newspaper content from various sources (PDF, images, online articles, or pasted text) and provides voice-guided reading, summarization, and navigation capabilities.

## Features

- **Multi-source Support**: Process content from PDF files, images, online articles, or pasted text
- **Voice Control**: Both command-line and GUI modes support voice commands for hands-free operation
- **Article Navigation**: Read specific articles, continue reading, navigate between articles
- **Content Summarization**: Get summaries of individual articles or entire pages
- **Headline Announcement**: Listen to all article headlines on a page
- **Adjustable Speech**: Control speech rate and voice selection
- **Multiple Interaction Styles**: Choose between guided, balanced, or brief assistant guidance
- **Caching System**: Avoids reprocessing the same content by caching structured results
- **Live Text Highlighting**: Visual feedback showing what's being spoken in real-time (GUI mode)
- **Comprehensive Controls**: Play, pause, stop, repeat, speed adjustment, voice change

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/newspaper_reader.git
   cd newspaper_reader
   ```

2. Create a virtual environment (recommended):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. **Important**: You need to obtain a Gemini API key for the NLP processing:
   - Get an API key from [Google AI Studio](https://makersuite.google.com/app/apikey)
   - Create a `.env` file in the project root with:
     ```
     GEMINI_API_KEY=your_api_key_here
     ```

5. **Note**: The project uses Vosk speech recognition models which are stored in the `model/` directory.
   These models are large and are intentionally excluded from version control via `.gitignore`.
   You need to download them manually:
   - English model: `vosk-model-en-in-0.5`
   - Hindi model: `vosk-model-hi-0.22`
   - Small English model (optional): `vosk-model-small-en-us-0.15`
   
   Download from: https://alphacephei.com/vosk/models
   Extract and place them in the `model/` directory.

## Usage

### Command Line Interface
```bash
python main.py --cli --source-type pdf --source path/to/your/newspaper.pdf
```

### Graphical User Interface
```bash
python main.py
```
This launches the GUI where you can:
1. Select your source (PDF, image, URL, or pasted text)
2. Click "Process Source" to analyze the content
3. Use the controls to read articles, adjust speech, etc.

### Voice Commands (in either mode)
Once a source is processed, you can use voice commands like:
- "read article [number]"
- "read headlines"
- "summary" or "page summary"
- "next article" / "previous article"
- "continue" / "pause" / "stop speech"
- "faster" / "slower"
- "help"

## Configuration

The project can be configured via:
- `config.py`: Adjust paths, OCR languages, timeouts, etc.
- `.env`: Set your GEMINI_API_KEY
- GUI: Adjust speech rate, voice, and interaction style

## Project Structure

```
newspaper_reader/
│
├── assistant/          # Core assistant logic
│   ├── core.py         # Main NewsAssistant class
│   └── dialogue.py     # Response templates
│
├── config.py           # Configuration settings
│
├── input/              # Input source handlers
│   ├── pdf_reader.py
│   ├── image_reader.py
│   ├── web_reader.py
│   └── source_loader.py
│
├── interaction/        # Article interaction logic
│   ├── reader.py
│   ├── selector.py
│   └── headlines.py
│
├── nlp/                # Natural Language Processing
│   ├── gemini_structurer.py  # Gemini AI integration
│   ├── controller.py         # Intent processing
│   └── fuzzy_intent.py       # Fuzzy matching for voice commands
│
├── ocr/                # Optical Character Recognition
│   ├── pipeline.py
│   └── parser.py
│
├── speech/             # Speech synthesis and recognition
│   ├── tts.py          # Text-to-speech
│   ├── listener.py     # Voice command listening
│   ├── normalize.py    # Text normalization
│   └── intent.py       # Intent recognition
│
├── state/              # Application state management
│   └── news_state.py
│
├── ui/                 # User Interface
│   └── app.py          # Tkinter GUI
│
├── utils/              # Utility functions
│   └── logger.py
│
├── main.py             # Application entry point
├── requirements.txt    # Python dependencies
└── README.md
```

## Dependencies

See `requirements.txt` for the complete list:
- edge-tts
- google-genai
- groq
- pdfplumber
- pillow
- pyaudio
- pygame
- pypdfium2
- pytesseract
- python-dotenv
- requests
- vosk

## Important Notes

1. **API Key**: The Gemini API key is required for article structuring. Without it, the fallback mechanism will treat the entire document as a single article.

2. **Model Files**: The Vosk speech recognition models are not included in the repository due to their large size. You must download them separately and place them in the `model/` directory.

3. **OCR Dependency**: Tesseract OCR must be installed on your system and the path configured in `config.py` if it's not in the default location.

4. **Large Files**: Sample PDFs and other large data files are excluded from version control. You can use your own newspaper PDFs or images for testing.

## Troubleshooting

- If you encounter issues with the Gemini API, verify your API key is correctly set in the `.env` file.
- For speech recognition issues, ensure the Vosk models are correctly placed in the `model/` directory.
- If OCR fails, check that Tesseract is installed and the path in `config.py` is correct.
- On some systems, you may need to install additional system dependencies for audio libraries (like PortAudio for pyaudio).

## Contributing

Feel free to submit issues and pull requests to improve the project.

## License

