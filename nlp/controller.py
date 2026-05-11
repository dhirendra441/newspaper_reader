import os
import json
import re
from groq import Groq
from dotenv import load_dotenv
from interaction.selector import (
    get_next_article_index,
    get_previous_article_index,
    select_article_from_command,
)
from nlp.fuzzy_intent import infer_fuzzy_decision
from state.news_state import CURRENT_PAGE

load_dotenv(override=True)

SYSTEM_PROMPT = """
You are an intent classifier for a voice-controlled newspaper reader.

User speech comes from speech recognition, so commands may be noisy natural language like:
- read the first news
- can you read headlines
- read article number two
- summarize the third article
- stop reading
- next news
- go to next article

Available actions:
- read_headlines
- read_article (requires index)
- summarize_article (requires index)
- page_summary
- scan_source
- continue_reading
- pause_reading
- repeat_last
- help
- speed_up
- slow_down
- stop_speaking
- turn_page
- stop
- fallback

Rules:
- Index starts from 0
- First news = index 0
- Second news = index 1
- Third news = index 2
- Always return JSON only
"""


def _get_api_key() -> str:
    return os.getenv("GROQ_API_KEY", "").strip()


def _get_client():
    api_key = _get_api_key()
    if not api_key:
        return None
    return Groq(api_key=api_key)


def _rule_based_decision(user_command: str):
    command = user_command.lower().strip()
    reading_status = CURRENT_PAGE["reading_status"]

    if not command:
        return {"action": "fallback"}

    if "stop speaking" in command or "be quiet" in command:
        return {"action": "stop_speaking"}

    if "stop" in command or "exit" in command or "quit" in command:
        return {"action": "stop"}

    if "turn page" in command or "next page" in command:
        return {"action": "turn_page"}

    if "scan" in command or "process source" in command or "load source" in command:
        return {"action": "scan_source"}

    if "help" in command:
        return {"action": "help"}

    if "page summary" in command or "page overview" in command or "top stories" in command:
        return {"action": "page_summary"}

    if "slower" in command:
        return {"action": "slow_down"}

    if "faster" in command:
        return {"action": "speed_up"}

    if "pause" in command:
        return {"action": "pause_reading"}

    if "resume" in command:
        return {"action": "continue_reading"}

    if "continue" in command or command == "yes" or command == "more":
        return {"action": "continue_reading"}

    if "repeat" in command:
        return {"action": "repeat_last"}

    if "headline" in command:
        return {"action": "read_headlines"}

    if "previous" in command or "back" in command:
        index = get_previous_article_index()
        if index is not None:
            return {"action": "read_article", "index": index}

    if "next" in command:
        index = get_next_article_index()
        if index is not None:
            return {"action": "read_article", "index": index}

    summary_like = (
        "summary" in command
        or "summarize" in command
        or "summery" in command
        or "seminary" in command
    )
    if summary_like:
        index = select_article_from_command(command)
        if index is None:
            index = CURRENT_PAGE["active_index"]
        if index is not None:
            return {"action": "summarize_article", "index": index}

    if "current article" in command and CURRENT_PAGE["active_index"] is not None:
        if "read" in command:
            return {"action": "read_article", "index": CURRENT_PAGE["active_index"]}
        return {"action": "summarize_article", "index": CURRENT_PAGE["active_index"]}

    read_like = (
        "read" in command
        or "news" in command
        or "article" in command
        or "headline" in command
    )
    if read_like:
        index = select_article_from_command(command)
        if index is not None:
            return {"action": "read_article", "index": index}
        if "current article" in command and CURRENT_PAGE["active_index"] is not None:
            return {"action": "read_article", "index": CURRENT_PAGE["active_index"]}
        return {"action": "read_headlines"}

    if reading_status in {"awaiting_command", "paused"} and command in {"yes", "okay", "ok"}:
        return {"action": "continue_reading"}

    return {"action": "fallback"}


def _should_skip_cloud_classifier(user_command: str) -> bool:
    tokens = re.findall(r"[a-z0-9]+", user_command.lower())
    if not tokens:
        return True
    return len(tokens) == 1 and len(tokens[0]) <= 3


def decide_action(user_command, articles):
    heuristic_decision = _rule_based_decision(user_command)
    if heuristic_decision["action"] != "fallback":
        if heuristic_decision["action"] == "read_headlines":
            fuzzy_decision = infer_fuzzy_decision(user_command, articles, CURRENT_PAGE)
            if fuzzy_decision["action"] == "read_article":
                return fuzzy_decision
        return heuristic_decision

    fuzzy_decision = infer_fuzzy_decision(user_command, articles, CURRENT_PAGE)
    if fuzzy_decision["action"] != "fallback":
        return fuzzy_decision

    if _should_skip_cloud_classifier(user_command):
        return {"action": "fallback"}

    client = _get_client()
    if client is None:
        return {"action": "fallback"}

    headlines = [f"{i}. {a['headline']}" for i, a in enumerate(articles)]

    user_prompt = f"""
User speech text:
"{user_command}"

Available headlines:
{chr(10).join(headlines)}

Determine the best matching action.

Return ONLY JSON in one of these formats:

{{ "action": "read_headlines" }}
{{ "action": "read_article", "index": 0 }}
{{ "action": "summarize_article", "index": 0 }}
{{ "action": "page_summary" }}
{{ "action": "scan_source" }}
{{ "action": "continue_reading" }}
{{ "action": "pause_reading" }}
{{ "action": "repeat_last" }}
{{ "action": "help" }}
{{ "action": "speed_up" }}
{{ "action": "slow_down" }}
{{ "action": "stop_speaking" }}
{{ "action": "turn_page" }}
{{ "action": "stop" }}
{{ "action": "fallback" }}
"""

    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0
        )

        response = completion.choices[0].message.content
        print("RAW LLM:", response)

        match = re.search(r"\{.*\}", response, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        else:
            return {"action": "fallback"}

    except Exception as e:
        print("GROQ ERROR:", e)
        return {"action": "fallback"}
