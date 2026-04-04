import os
import json
import re
from groq import Groq
from dotenv import load_dotenv
load_dotenv(override=True)

API_KEY = os.getenv("GROQ_API_KEY")
print("Loaded API KEY:", API_KEY)

client = Groq(api_key=API_KEY)
SYSTEM_PROMPT = """
You are an intent classifier for a voice-controlled newspaper reader.

User speech comes from Whisper speech recognition, so commands may be natural language like:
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
- stop
- fallback

Rules:
- Index starts from 0
- First news = index 0
- Second news = index 1
- Third news = index 2
- Always return JSON only
"""
def decide_action(user_command, articles):
    if not API_KEY:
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