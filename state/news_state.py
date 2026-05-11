import re


# Holds the currently processed newspaper page in memory

CURRENT_PAGE = {
    "processed": False,
    "articles": [],
    "last_read_index": None,
    "active_index": None,
    "raw_text": "",
    "source_kind": "",
    "source_value": "",
    "source_label": "",
    "page_overview": "",
    "reading_chunks": [],
    "next_chunk_index": 0,
    "last_chunk_index": None,
    "last_spoken_text": "",
    "current_reading_text": "",
    "current_reading_label": "",
    "current_reading_kind": "",
    "current_reading_chunk_index": None,
    "current_reading_word_spans": [],
    "current_reading_word_timings": [],
    "current_reading_word_count": 0,
    "current_reading_started_at": 0.0,
    "current_reading_duration_seconds": 0.0,
    "reading_status": "idle",
    "reading_prompt": "",
    "assistant_style": "guided",
}


def reset_page():
    CURRENT_PAGE.update(
        {
            "processed": False,
            "articles": [],
            "last_read_index": None,
            "active_index": None,
            "raw_text": "",
            "page_overview": "",
            "reading_chunks": [],
            "next_chunk_index": 0,
            "last_chunk_index": None,
            "last_spoken_text": "",
            "current_reading_text": "",
            "current_reading_label": "",
            "current_reading_kind": "",
            "current_reading_chunk_index": None,
            "current_reading_word_spans": [],
            "current_reading_word_timings": [],
            "current_reading_word_count": 0,
            "current_reading_started_at": 0.0,
            "current_reading_duration_seconds": 0.0,
            "reading_status": "idle",
            "reading_prompt": "",
        }
    )


def set_source(source_kind: str, source_value: str, source_label: str = ""):
    CURRENT_PAGE["source_kind"] = source_kind
    CURRENT_PAGE["source_value"] = source_value
    CURRENT_PAGE["source_label"] = source_label or source_value


def store_processed_articles(raw_text: str, articles: list[dict]):
    CURRENT_PAGE["raw_text"] = raw_text
    CURRENT_PAGE["articles"] = articles
    CURRENT_PAGE["processed"] = True
    CURRENT_PAGE["last_read_index"] = None
    CURRENT_PAGE["active_index"] = 0 if articles else None
    CURRENT_PAGE["page_overview"] = ""
    reset_reading_session()


def reset_reading_session():
    CURRENT_PAGE["reading_chunks"] = []
    CURRENT_PAGE["next_chunk_index"] = 0
    CURRENT_PAGE["last_chunk_index"] = None
    CURRENT_PAGE["last_spoken_text"] = ""
    CURRENT_PAGE["current_reading_text"] = ""
    CURRENT_PAGE["current_reading_label"] = ""
    CURRENT_PAGE["current_reading_kind"] = ""
    CURRENT_PAGE["current_reading_chunk_index"] = None
    CURRENT_PAGE["current_reading_word_spans"] = []
    CURRENT_PAGE["current_reading_word_timings"] = []
    CURRENT_PAGE["current_reading_word_count"] = 0
    CURRENT_PAGE["current_reading_started_at"] = 0.0
    CURRENT_PAGE["current_reading_duration_seconds"] = 0.0
    if CURRENT_PAGE["processed"]:
        CURRENT_PAGE["reading_status"] = "ready"
    else:
        CURRENT_PAGE["reading_status"] = "idle"
    CURRENT_PAGE["reading_prompt"] = ""


def store_page_overview(page_overview: str):
    CURRENT_PAGE["page_overview"] = page_overview


def set_assistant_style(style: str):
    CURRENT_PAGE["assistant_style"] = style


def start_reading_session(index: int, chunks: list[str]):
    CURRENT_PAGE["active_index"] = index
    CURRENT_PAGE["last_read_index"] = index
    CURRENT_PAGE["reading_chunks"] = chunks
    CURRENT_PAGE["next_chunk_index"] = 0
    CURRENT_PAGE["last_chunk_index"] = None
    CURRENT_PAGE["last_spoken_text"] = ""
    CURRENT_PAGE["current_reading_text"] = ""
    CURRENT_PAGE["current_reading_label"] = ""
    CURRENT_PAGE["current_reading_kind"] = ""
    CURRENT_PAGE["current_reading_chunk_index"] = None
    CURRENT_PAGE["current_reading_word_spans"] = []
    CURRENT_PAGE["current_reading_word_timings"] = []
    CURRENT_PAGE["current_reading_word_count"] = 0
    CURRENT_PAGE["current_reading_started_at"] = 0.0
    CURRENT_PAGE["current_reading_duration_seconds"] = 0.0
    CURRENT_PAGE["reading_status"] = "ready"
    CURRENT_PAGE["reading_prompt"] = ""


def mark_spoken_chunk(chunk_text: str, spoken_index: int):
    CURRENT_PAGE["last_spoken_text"] = chunk_text
    CURRENT_PAGE["last_chunk_index"] = spoken_index
    CURRENT_PAGE["next_chunk_index"] = spoken_index + 1


def set_current_reading(
    text: str,
    label: str = "",
    kind: str = "assistant",
    chunk_index: int | None = None,
    started_at: float = 0.0,
    duration_seconds: float = 0.0,
    word_timings: list[dict] | None = None,
):
    word_spans = [(match.start(), match.end()) for match in re.finditer(r"\S+", text or "")]
    normalized_timings = []
    for timing in word_timings or []:
        try:
            start = float(timing.get("start", 0.0))
            duration = float(timing.get("duration", 0.0))
        except (TypeError, ValueError, AttributeError):
            continue
        normalized_timings.append(
            {
                "start": max(0.0, start),
                "end": max(0.0, start + max(0.0, duration)),
                "text": str(timing.get("text", "")),
            }
        )

    CURRENT_PAGE["current_reading_text"] = text or ""
    CURRENT_PAGE["current_reading_label"] = label or ""
    CURRENT_PAGE["current_reading_kind"] = kind or "assistant"
    CURRENT_PAGE["current_reading_chunk_index"] = chunk_index
    CURRENT_PAGE["current_reading_word_spans"] = word_spans
    CURRENT_PAGE["current_reading_word_timings"] = normalized_timings
    CURRENT_PAGE["current_reading_word_count"] = len(word_spans)
    CURRENT_PAGE["current_reading_started_at"] = started_at
    CURRENT_PAGE["current_reading_duration_seconds"] = duration_seconds


def set_reading_status(status: str, prompt: str = ""):
    CURRENT_PAGE["reading_status"] = status
    CURRENT_PAGE["reading_prompt"] = prompt
