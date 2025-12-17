# list_gemini_models.py
import os
from dotenv import load_dotenv
import requests
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
if not API_KEY:
    raise SystemExit("Set GOOGLE_API_KEY in .env")

url = f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}"
r = requests.get(url, timeout=15)
if r.status_code != 200:
    print("HTTP", r.status_code, r.text)
    raise SystemExit("Failed to list models. Check API key/permissions.")

js = r.json()
models = js.get("models", js)
print("=== models (name -> supportedMethods / metadata snippet) ===")
for m in models:
    name = m.get("name") or m.get("model") or m.get("modelName")
    methods = m.get("supportedMethods") or m.get("capabilities") or m.get("supportedGenerationMethods", [])
    print("-", name, "->", methods)
