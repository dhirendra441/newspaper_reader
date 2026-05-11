import os
import json
import re
import hashlib
from dotenv import load_dotenv
from google import genai
from google.genai import types

MODEL_NAME = "models/gemini-2.5-flash"
CACHE_DIR = "cache"

load_dotenv(override=True)


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def get_cache_filename(text: str):
    """
    Create unique cache filename based on text hash.
    """
    os.makedirs(CACHE_DIR, exist_ok=True)
    text_hash = hashlib.md5(text.encode()).hexdigest()
    return os.path.join(CACHE_DIR, f"{text_hash}.json")


def structure_newspaper(raw_text: str, use_cache=True):
    """
    Convert raw OCR newspaper text into structured articles.
    Uses cache per file to avoid repeated Gemini calls.
    """

    # =========================
    # Cache handling
    # =========================
    cache_file = get_cache_filename(raw_text)
    print("Cache file:", cache_file)
    if use_cache and os.path.exists(cache_file):
        print("Loading structured articles from cache...")
        with open(cache_file, "r", encoding="utf-8") as f:
            return json.load(f)

    prompt = f"""
You are processing RAW OCR text from a PRINTED NEWSPAPER PAGE.

This page may contain MULTIPLE UNRELATED NEWS STORIES.

-------------------------
STEP 1 – ANALYZE (internally)
-------------------------
- Identify DISTINCT NEWS TOPICS.
- A topic change is indicated by:
  • different subject (corruption vs accident)
  • different people or locations
  • different event type

-------------------------
STEP 2 – SPLIT (mandatory)
-------------------------
- EACH topic MUST become a SEPARATE article.
- DO NOT merge unrelated events.
- If two sentences describe different events, they MUST be different articles.

-------------------------
ARTICLE RULES
-------------------------
- Ignore newspaper metadata (date, price, website, volume).
- Create a CLEAR spoken-friendly headline.
- Assign one category from:
  corruption, accident, politics, crime, public_notice, general
- Clean OCR noise (broken words, hyphens).
- Body must ONLY contain text related to that article.
- Summary: 1 short sentence.

-------------------------
STRICT OUTPUT FORMAT (JSON ONLY)
-------------------------

CRITICAL:
- Output MUST be valid JSON.
- Do NOT include ```json or ``` markers.
- Do NOT include any explanation or text outside JSON.
- Response must start with {{ and end with }}.

Return EXACTLY this structure:

{{
  "articles": [
    {{
      "id": 1,
      "headline": "...",
      "category": "...",
      "summary": "...",
      "body": "..."
    }}
  ]
}}

IMPORTANT:
- If you detect MORE THAN ONE topic, you MUST return MORE THAN ONE article.

-------------------------
OCR TEXT
-------------------------
\"\"\"
{raw_text}
\"\"\"
"""

    try:
        print("Calling Gemini to structure articles...")
        client = _get_client()
        if client is None:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=8000
            )
        )

        text = response.text.strip()

        # ===== DEBUG OUTPUT =====
        print("\n====== RAW GEMINI RESPONSE ======\n")
        print(text)
        print("\n================================\n")

        # ===== CLEAN RESPONSE =====
        text = re.sub(r"```json|```", "", text).strip()

        # Extract JSON safely
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            text = match.group(0)

        # ===== PARSE JSON =====
        parsed = json.loads(text)

        # ===== VALIDATE =====
        if (
            "articles" in parsed
            and isinstance(parsed["articles"], list)
            and len(parsed["articles"]) > 0
        ):
            # Save to cache
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(parsed, f, indent=2)

            print("Saved structured articles to cache.")
            return parsed

    except Exception as e:
        print("ERROR:", e)

    # ===== FALLBACK =====
    return {
        "articles": [
            {
                "id": 1,
                "headline": "News Article",
                "category": "general",
                "summary": raw_text[:200],
                "body": raw_text
            }
        ]
    }
