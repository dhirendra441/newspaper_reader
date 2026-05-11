import argparse
import time

from assistant.core import NewsAssistant
from config import DEFAULT_INPUT_SOURCE
from speech.tts import is_currently_speaking
from ui.app import launch_ui


def run_cli(source_kind: str, source_value: str):
    from speech.listener import listen

    assistant = NewsAssistant(speak_output=True)
    assistant.configure_source(source_kind, source_value)
    assistant._speak("I am ready. You can speak anytime.")
    time.sleep(1)

    while True:
        if is_currently_speaking():
            time.sleep(0.3)
            continue

        command = listen()
        if not command:
            continue

        result = assistant.handle_command(command)
        if result.get("action") == "stop":
            break
        time.sleep(0.3)


def build_parser():
    parser = argparse.ArgumentParser(description="AI Newspaper Assistant")
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run the original microphone-driven flow in the terminal.",
    )
    parser.add_argument(
        "--source-type",
        choices=("pdf", "image", "url", "text"),
        default="pdf",
        help="Source type to use for the first session.",
    )
    parser.add_argument(
        "--source",
        default=str(DEFAULT_INPUT_SOURCE),
        help="Default source path, URL, or pasted text content.",
    )
    return parser


def main():
    args = build_parser().parse_args()
    if args.cli:
        run_cli(args.source_type, args.source)
        return
    launch_ui(default_source_type=args.source_type, default_source=args.source)


if __name__ == "__main__":
    main()
