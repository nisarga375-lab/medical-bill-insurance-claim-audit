import os
from google import genai

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("GEMINI_API_KEY is not set in this terminal.")

client = genai.Client(api_key=api_key)
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Explain in two simple sentences why hospital bills should be audited."
)
print("SUCCESS! Gemini is connected.")
print(response.text)
