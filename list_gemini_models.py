import os
from google import genai

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

print("Available models:\n")

for model in client.models.list():
    print("Model name:", model.name)
    print("Raw model object:", model)
    print("-" * 40)
