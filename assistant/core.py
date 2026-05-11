from collections import defaultdict
from pathlib import Path
import re
import threading
import time

from assistant.dialogue import (
    PROMPTS,
    build_page_overview,
    chunk_article_for_voice,
)
from input.source_loader import infer_source_type, load_source_text
from interaction.reader import get_article_by_index, summarize_article_by_index
from nlp.controller import decide_action
from nlp.gemini_structurer import structure_newspaper
from speech.normalize import normalize_text
from speech.tts import (
    change_speech_rate,
    get_available_voices,
    get_speech_settings,
    is_currently_speaking,
    set_speech_rate as apply_speech_rate,
    set_speech_voice as apply_speech_voice,
    speak,
    stop_speaking,
)
from state.news_state import (
    CURRENT_PAGE,
    mark_spoken_chunk,
    reset_page,
    reset_reading_session,
    set_assistant_style,
    set_current_reading,
    set_reading_status,
    set_source,
    start_reading_session,
    store_page_overview,
    store_processed_articles,
)


class NewsAssistant:
    def __init__(
        self,
        speak_output: bool = True,
        status_callback=None,
        guidance_style: str = "guided",
    ):
        self.speak_output = speak_output
        self.status_callback = status_callback
        self._lock = threading.RLock()
        self._prompt_counters = defaultdict(int)
        self.set_guidance_style(guidance_style)
        voices = get_available_voices()
        if voices:
            apply_speech_voice(voices[0])

    def _log(self, message: str):
        print(message)
        if self.status_callback is not None:
            self.status_callback(message)

    def _choose_prompt(self, key: str) -> str:
        options = PROMPTS[key]
        index = self._prompt_counters[key] % len(options)
        self._prompt_counters[key] += 1
        return options[index]

    def _estimate_speech_duration(self, text: str) -> float:
        word_count = len(re.findall(r"\S+", text or ""))
        if not word_count:
            return 0.0

        rate = get_speech_settings()["rate"]
        speed_factor = max(0.6, min(1.5, 1 + (rate * 0.08)))
        words_per_minute = 155 * speed_factor
        punctuation_pauses = len(re.findall(r"[,.!?;:]", text or "")) * 0.07
        return max(0.9, (word_count / words_per_minute) * 60 + punctuation_pauses)

    def _speak(
        self,
        text: str,
        interrupt: bool = False,
        live_text: str | None = None,
        live_label: str = "",
        live_kind: str = "assistant",
        live_chunk_index: int | None = None,
    ) -> bool:
        if not text:
            return True

        displayed_text = live_text if live_text is not None else text
        duration_seconds = self._estimate_speech_duration(displayed_text)

        set_current_reading(
            displayed_text,
            live_label or "Assistant is speaking",
            live_kind,
            live_chunk_index,
            started_at=0.0,
            duration_seconds=duration_seconds,
        )

        def mark_playback_started(
            actual_duration_seconds: float | None = None,
            word_timings: list[dict] | None = None,
        ):
            synced_duration = (
                actual_duration_seconds
                if actual_duration_seconds and actual_duration_seconds > 0
                else duration_seconds
            )
            set_current_reading(
                displayed_text,
                live_label or "Assistant is speaking",
                live_kind,
                live_chunk_index,
                started_at=time.monotonic(),
                duration_seconds=synced_duration,
                word_timings=word_timings,
            )

        self._log(f"Assistant: {text}")
        if not self.speak_output:
            mark_playback_started()
            return True
        return speak(
            text,
            interrupt=interrupt,
            on_playback_start=mark_playback_started,
        )

    def get_snapshot(self) -> dict:
        article = None
        if CURRENT_PAGE["active_index"] is not None:
            article = get_article_by_index(CURRENT_PAGE["active_index"])

        speech_settings = get_speech_settings()
        return {
            "processed": CURRENT_PAGE["processed"],
            "source_label": CURRENT_PAGE["source_label"],
            "article_count": len(CURRENT_PAGE["articles"]),
            "active_index": CURRENT_PAGE["active_index"],
            "last_read_index": CURRENT_PAGE["last_read_index"],
            "page_overview": CURRENT_PAGE["page_overview"],
            "reading_status": CURRENT_PAGE["reading_status"],
            "reading_prompt": CURRENT_PAGE["reading_prompt"],
            "current_reading_text": CURRENT_PAGE["current_reading_text"],
            "current_reading_label": CURRENT_PAGE["current_reading_label"],
            "current_reading_kind": CURRENT_PAGE["current_reading_kind"],
            "current_reading_chunk_index": CURRENT_PAGE["current_reading_chunk_index"],
            "current_reading_word_spans": list(CURRENT_PAGE["current_reading_word_spans"]),
            "current_reading_word_timings": list(CURRENT_PAGE["current_reading_word_timings"]),
            "current_reading_word_count": CURRENT_PAGE["current_reading_word_count"],
            "current_reading_started_at": CURRENT_PAGE["current_reading_started_at"],
            "current_reading_duration_seconds": CURRENT_PAGE["current_reading_duration_seconds"],
            "next_chunk_index": CURRENT_PAGE["next_chunk_index"],
            "total_chunks": len(CURRENT_PAGE["reading_chunks"]),
            "assistant_style": CURRENT_PAGE["assistant_style"],
            "current_headline": article.get("headline", "") if article else "",
            "speech_rate": speech_settings["rate"],
            "speech_voice": speech_settings["voice"],
            "available_voices": speech_settings["voices"],
            "is_speaking": is_currently_speaking(),
        }

    def set_guidance_style(self, style: str):
        normalized = (style or "guided").strip().lower()
        if normalized not in {"guided", "balanced", "brief"}:
            normalized = "guided"
        set_assistant_style(normalized)
        self._log(f"Assistant style set to {normalized}.")

    def set_speech_rate(self, rate: int):
        apply_speech_rate(rate)
        updated = get_speech_settings()["rate"]
        self._log(f"Speech rate set to {updated}.")
        return updated

    def adjust_speech_rate(self, delta: int):
        updated = change_speech_rate(delta)
        self._log(f"Speech rate changed to {updated}.")
        return updated

    def set_speech_voice(self, voice_name: str):
        apply_speech_voice(voice_name)
        current_voice = get_speech_settings()["voice"]
        self._log(f"Voice set to {current_voice or 'default'}.")
        return current_voice

    def configure_source(self, source_kind: str, source_value: str):
        normalized_value = source_value.strip()
        label = normalized_value
        if source_kind in {"pdf", "image"} and normalized_value:
            label = str(Path(normalized_value).resolve())
        set_source(source_kind, normalized_value, label)
        self._log(f"Source set to {source_kind}: {label}")

    def ensure_source(self, source_kind: str | None = None, source_value: str | None = None):
        if source_kind and source_value is not None:
            self.configure_source(source_kind, source_value)

        if not CURRENT_PAGE["source_value"]:
            raise ValueError("Choose a source before scanning.")

        if not CURRENT_PAGE["source_kind"]:
            inferred_kind = infer_source_type(CURRENT_PAGE["source_value"])
            self.configure_source(inferred_kind, CURRENT_PAGE["source_value"])

    def _build_scan_message(self, articles: list[dict]) -> str:
        intro = self._choose_prompt("scan_ready").format(count=len(articles))
        overview = CURRENT_PAGE["page_overview"]
        hint = self._choose_prompt("scan_hint")

        if CURRENT_PAGE["assistant_style"] == "brief":
            return f"{intro} {hint}"

        if CURRENT_PAGE["assistant_style"] == "balanced":
            return f"{intro} {overview} {hint}"

        return f"{intro} {overview} {hint}"

    def load_source(
        self,
        source_kind: str | None = None,
        source_value: str | None = None,
        announce_after_scan: bool = False,
    ) -> list[dict]:
        with self._lock:
            self.ensure_source(source_kind, source_value)
            source_kind = CURRENT_PAGE["source_kind"]
            source_value = CURRENT_PAGE["source_value"]
            set_reading_status("thinking", "Scanning the selected source.")

        self._log("Scanning selected source...")
        raw_text = load_source_text(source_kind, source_value)
        structured = structure_newspaper(raw_text)
        articles = structured.get("articles", [])

        with self._lock:
            store_processed_articles(raw_text, articles)
            store_page_overview(build_page_overview(articles))
            set_reading_status("ready", self._choose_prompt("scan_hint"))

        self._log(f"Structured {len(articles)} article(s).")

        if not articles:
            self._speak(
                "I could not find any news articles.",
                interrupt=True,
                live_label="Scan result",
                live_kind="scan_result",
            )
            return []

        if announce_after_scan:
            self.announce_headlines()
        else:
            self._speak(
                self._build_scan_message(articles),
                interrupt=True,
                live_label="Page scan complete",
                live_kind="page_overview",
            )

        return articles

    def ensure_processed(self):
        if not CURRENT_PAGE["processed"]:
            self.load_source()

    def get_articles(self) -> list[dict]:
        return CURRENT_PAGE["articles"]

    def get_article(self, index: int):
        return get_article_by_index(index)

    def _prepare_reading_session(self, index: int):
        article = get_article_by_index(index)
        if article is None:
            raise ValueError("Invalid article number.")

        chunks = chunk_article_for_voice(
            article.get("body", ""),
            style=CURRENT_PAGE["assistant_style"],
        )
        if not chunks:
            fallback_text = article.get("summary") or "I could not find readable text for this article."
            chunks = [fallback_text]

        start_reading_session(index, chunks)
        return article, chunks

    def _speak_follow_up_prompt(self, prompt_key: str, fallback_status: str = "awaiting_command"):
        prompt = self._choose_prompt(prompt_key)
        set_reading_status(fallback_status, prompt)
        self._speak(prompt)
        return prompt

    def announce_headlines(self):
        self.ensure_processed()
        articles = list(CURRENT_PAGE["articles"])
        headlines = [article.get("headline", "No headline") for article in articles]

        if not headlines:
            self._speak("No headlines found.", interrupt=True)
            return []

        intro = f"I found {len(headlines)} headlines."
        if not self._speak(
            intro,
            interrupt=True,
            live_label="Reading headlines",
            live_kind="headline_intro",
        ):
            set_reading_status("paused", self._choose_prompt("pause"))
            return headlines

        for index, headline in enumerate(headlines, start=1):
            finished = self._speak(
                f"Story {index}. {headline}",
                live_label=f"Headline {index} of {len(headlines)}",
                live_kind="headline",
            )
            if not finished:
                set_reading_status("paused", self._choose_prompt("pause"))
                return headlines

        set_reading_status("awaiting_command", self._choose_prompt("scan_hint"))
        self._log("Headlines announced.")
        return headlines

    def speak_page_summary(self):
        self.ensure_processed()
        summary = CURRENT_PAGE["page_overview"] or build_page_overview(CURRENT_PAGE["articles"])
        store_page_overview(summary)
        intro = self._choose_prompt("page_overview")
        hint = self._choose_prompt("scan_hint")
        completed = self._speak(
            f"{intro} {summary} {hint}",
            interrupt=True,
            live_label="Page summary",
            live_kind="page_summary",
        )
        set_reading_status("awaiting_command", hint if completed else self._choose_prompt("pause"))
        return summary

    def _build_article_intro(self, index: int, article: dict) -> str:
        base = self._choose_prompt("article_intro").format(
            number=index + 1,
            headline=article.get("headline", "Untitled article"),
        )

        if CURRENT_PAGE["assistant_style"] == "guided":
            summary = article.get("summary", "").strip()
            if summary:
                return f"{base} Quick summary: {summary}"
        return base

    def _deliver_next_chunk(self, interrupt: bool = False):
        with self._lock:
            chunks = list(CURRENT_PAGE["reading_chunks"])
            next_index = CURRENT_PAGE["next_chunk_index"]

        if not chunks:
            set_reading_status("ready", self._choose_prompt("scan_hint"))
            return {"done": True, "message": "No reading session is active."}

        if next_index >= len(chunks):
            prompt = self._choose_prompt("finished_article")
            completed = self._speak(prompt, interrupt=interrupt)
            set_reading_status("finished" if completed else "paused", prompt)
            return {"done": True, "prompt": prompt}

        chunk = chunks[next_index]
        remaining = len(chunks) - next_index - 1
        if remaining > 0:
            prompt = self._choose_prompt("continue_hint")
            spoken_text = f"{chunk} {prompt}" if CURRENT_PAGE["assistant_style"] != "brief" else chunk
            next_status = "awaiting_command"
        else:
            prompt = self._choose_prompt("finished_article")
            spoken_text = f"{chunk} {prompt}"
            next_status = "finished"

        set_reading_status("speaking", prompt)
        active_index = CURRENT_PAGE["active_index"]
        article_label = (
            f"Article {active_index + 1}, part {next_index + 1} of {len(chunks)}"
            if active_index is not None
            else f"Part {next_index + 1} of {len(chunks)}"
        )
        completed = self._speak(
            spoken_text,
            interrupt=interrupt,
            live_text=spoken_text,
            live_label=article_label,
            live_kind="article_chunk",
            live_chunk_index=next_index,
        )

        if completed:
            mark_spoken_chunk(chunk, next_index)
            set_reading_status(next_status, prompt)
        else:
            set_reading_status("paused", self._choose_prompt("pause"))

        return {
            "done": next_status == "finished",
            "chunk": chunk,
            "remaining": remaining,
            "completed": completed,
        }

    def read_article(self, index: int):
        self.ensure_processed()
        article, _chunks = self._prepare_reading_session(index)
        intro = self._build_article_intro(index, article)
        set_reading_status("speaking", "Starting the selected article.")
        intro_completed = self._speak(
            intro,
            interrupt=True,
            live_label=f"Opening article {index + 1}",
            live_kind="article_intro",
        )
        if not intro_completed:
            set_reading_status("paused", self._choose_prompt("pause"))
            return {
                "article": article,
                "interrupted": True,
            }

        self._log(f"Opened article {index + 1}: {article.get('headline', 'Untitled')}")
        delivery = self._deliver_next_chunk(interrupt=False)
        return {
            "article": article,
            **delivery,
        }

    def continue_reading(self):
        self.ensure_processed()
        if CURRENT_PAGE["reading_status"] == "paused":
            resume_prompt = self._choose_prompt("resume")
            if not self._speak(resume_prompt, interrupt=True):
                set_reading_status("paused", self._choose_prompt("pause"))
                return {"done": False, "completed": False}

        return self._deliver_next_chunk(interrupt=True)

    def pause_reading(self):
        stop_speaking()
        prompt = self._choose_prompt("pause")
        set_reading_status("paused", prompt)
        self._speak(prompt, interrupt=True)
        return prompt

    def stop_output(self):
        stopped = stop_speaking()
        prompt = self._choose_prompt("stop_speaking")
        next_status = "paused" if CURRENT_PAGE["reading_chunks"] else "ready"
        set_reading_status(next_status, CURRENT_PAGE["reading_prompt"] or prompt)
        set_current_reading(prompt, "Speech stopped", "assistant")
        self._log(f"Assistant: {prompt}")
        return stopped

    def repeat_last(self):
        text = CURRENT_PAGE["last_spoken_text"]
        if not text:
            fallback = "I do not have a recent section to repeat yet."
            self._speak(fallback, interrupt=True)
            return fallback

        prompt = self._choose_prompt("repeat")
        completed = self._speak(f"{prompt} {text}", interrupt=True)
        if completed:
            set_reading_status("awaiting_command", CURRENT_PAGE["reading_prompt"])
        else:
            set_reading_status("paused", self._choose_prompt("pause"))
        return text

    def summarize_article(self, index: int | None = None):
        self.ensure_processed()
        resolved_index = CURRENT_PAGE["active_index"] if index is None else index
        if resolved_index is None:
            raise ValueError("Choose an article before asking for a summary.")

        summary = summarize_article_by_index(resolved_index, speak_output=False)
        if summary is None:
            raise ValueError("Invalid article number.")

        hint = self._choose_prompt("continue_hint")
        completed = self._speak(
            f"{summary} {hint}",
            interrupt=True,
            live_label=f"Summary of article {resolved_index + 1}",
            live_kind="article_summary",
        )
        set_reading_status("awaiting_command" if completed else "paused", hint)
        self._log(f"Summarized article {resolved_index + 1}.")
        return summary

    def help_user(self):
        prompt = self._choose_prompt("help")
        self._speak(prompt, interrupt=True)
        set_reading_status("awaiting_command", prompt)
        return prompt

    def turn_page(self):
        stop_speaking()
        with self._lock:
            reset_page()
            reset_reading_session()
        message = "Ready for a new page. Choose another source whenever you are ready."
        self._speak(message, interrupt=True)
        self._log("Page state reset.")

    def handle_command(self, command: str):
        normalized = normalize_text(command or "").strip()
        if not normalized:
            return {"action": "fallback", "message": "No command detected."}

        self._log(f"User command: {normalized}")
        decision = decide_action(normalized, CURRENT_PAGE["articles"])
        action = decision.get("action", "fallback")
        original_action = action

        if action == "turn_page":
            self.turn_page()
            return {"action": action}

        if action == "stop_speaking":
            self.stop_output()
            return {"action": action}

        if action == "stop":
            self.stop_output()
            self._speak("Alright, stopping.", interrupt=True)
            return {"action": action}

        if action == "help":
            prompt = self.help_user()
            return {"action": action, "help": prompt}

        if action == "scan_source":
            articles = self.load_source()
            return {"action": action, "articles": articles}

        if action == "speed_up":
            updated_rate = self.adjust_speech_rate(1)
            message = self._choose_prompt("speed_up")
            self._speak(message, interrupt=True)
            return {"action": action, "rate": updated_rate}

        if action == "slow_down":
            updated_rate = self.adjust_speech_rate(-1)
            message = self._choose_prompt("slow_down")
            self._speak(message, interrupt=True)
            return {"action": action, "rate": updated_rate}

        if action == "pause_reading":
            prompt = self.pause_reading()
            return {"action": action, "message": prompt}

        if action == "continue_reading":
            result = self.continue_reading()
            return {"action": action, **result}

        if action == "repeat_last":
            text = self.repeat_last()
            return {"action": action, "text": text}

        if action in {"read_headlines", "read_article", "summarize_article", "page_summary"}:
            if not CURRENT_PAGE["processed"]:
                self.ensure_processed()
                decision = decide_action(normalized, CURRENT_PAGE["articles"])
                action = decision.get("action", action)
                if (
                    original_action == "read_headlines"
                    and action == "read_headlines"
                    and any(token in normalized for token in ("read current article", "read article", "read news", "read current"))
                ):
                    action = "read_article"
                    decision = {"action": "read_article", "index": CURRENT_PAGE["active_index"] or 0}

        if action == "read_headlines":
            headlines = self.announce_headlines()
            return {"action": action, "headlines": headlines}

        if action == "page_summary":
            summary = self.speak_page_summary()
            return {"action": action, "summary": summary}

        if action == "read_article":
            index = decision.get("index")
            if index is None:
                self._speak("Please specify which article to open.", interrupt=True)
                return {"action": "fallback"}
            article_result = self.read_article(index)
            return {"action": action, "index": index, **article_result}

        if action == "summarize_article":
            index = decision.get("index", CURRENT_PAGE["active_index"])
            summary = self.summarize_article(index)
            return {"action": action, "index": index, "summary": summary}

        fallback = self._choose_prompt("fallback")
        self._speak(fallback, interrupt=True)
        set_reading_status("awaiting_command", fallback)
        return {"action": "fallback"}

    def listen_for_command(self, stop_event=None, timeout_seconds=None):
        from speech.listener import listen

        self._log("Listening for a voice command...")
        command = listen(stop_event=stop_event, timeout_seconds=timeout_seconds)
        if command:
            normalized = normalize_text(command)
            self._log(f"Heard: {normalized}")
            return normalized
        return ""

    def listen_and_handle_once(self, stop_event=None, timeout_seconds=None):
        command = self.listen_for_command(
            stop_event=stop_event,
            timeout_seconds=timeout_seconds,
        )
        if not command:
            return {"action": "fallback", "message": "No command detected."}
        return self.handle_command(command)
