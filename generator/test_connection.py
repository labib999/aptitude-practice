import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(
        timeout=120000
    )
)

print("Connecting to Gemini 3.5 Flash...")

try:
    response = client.models.generate_content(
        model="gemini-3.5-flash",
        contents="Reply with exactly: CONNECTION SUCCESSFUL"
    )

    print("Response:", response.text)

except Exception as e:
    print("Error:", type(e).__name__, e)