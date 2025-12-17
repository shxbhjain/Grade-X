# llm_processor.py
import os
import re
import json
import requests
from dotenv import load_dotenv

load_dotenv()

# Try import google SDK (optional). If missing, we'll still allow model picking via REST.
try:
    import google.generativeai as genai
except Exception:
    genai = None

API_KEY = os.getenv("GOOGLE_API_KEY")
# Allow MODEL to be set in .env; if not, we'll try to auto-pick one.
MODEL = os.getenv("MODEL")  # may be None

# If no API key, keep going but we will fallback to dummy analyzer
if API_KEY and genai:
    try:
        genai.configure(api_key=API_KEY)
    except Exception as e:
        print("[llm/gemini] genai.configure error:", repr(e))

PROMPT_TEMPLATE = """
You are an email-analysis agent. 
Return ONLY valid JSON. No explanations.

Schema:
{
  "category": "Deadline | Assignment | Meeting | Spam | Info | Other",
  "summary": "1 sentence summary",
  "tasks": ["task1", "task2"],
  "deadlines": ["YYYY-MM-DD" or "None"],
  "importance": "High | Medium | Low"
}

Email:
Subject: <<SUBJECT>>
Body: <<BODY>>

Return ONLY JSON.
"""

# -----------------------
# Helper: list models via REST API
# -----------------------
def list_models_rest(api_key):
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    try:
        r = requests.get(url, timeout=15)
    except Exception as e:
        print("[llm/gemini] list_models REST call failed:", repr(e))
        return None
    if r.status_code != 200:
        print("[llm/gemini] list_models HTTP", r.status_code, r.text[:400])
        return None
    try:
        return r.json()
    except Exception as e:
        print("[llm/gemini] could not parse list_models JSON:", repr(e))
        return None

def pick_first_text_model(api_key):
    """
    Return a model name string that supports text generation, or None.
    """
    js = list_models_rest(api_key)
    if not js:
        return None
    models = js.get("models", js)  # some responses put models under "models"
    for m in models:
        name = m.get("name") or m.get("model") or m.get("modelName")
        methods = m.get("supportedMethods") or m.get("capabilities") or []
        # heuristics: look for generateContent / generate or TEXT in capabilities
        if not name:
            continue
        if isinstance(methods, list):
            if "generateContent" in methods or "generate" in methods:
                return name
        else:
            if "generate" in str(methods).lower() or "text" in str(methods).lower():
                return name
    # fallback: return first model name
    if models and isinstance(models, list):
        first = models[0].get("name") or models[0].get("model")
        return first
    return None

# ensure MODEL is set (try auto-pick)
if not MODEL and API_KEY:
    try:
        picked = pick_first_text_model(API_KEY)
        if picked:
            MODEL = picked
            print(f"[llm/gemini] auto-picked model: {MODEL} (set MODEL in .env to lock this)")
        else:
            print("[llm/gemini] no suitable model auto-picked; set MODEL in .env manually")
    except Exception as e:
        print("[llm/gemini] model auto-pick failed:", repr(e))

# -----------------------
# JSON extraction helper
# -----------------------
def _extract_json_from_text(text: str):
    if not text:
        return None
    m = re.search(r'\{(?:[^{}]|\n|\r)*\}', text, flags=re.DOTALL)
    if not m:
        return None
    candidate = m.group(0)
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        cleaned = candidate.strip().strip("`")
        cleaned = re.sub(r',\s*}', '}', cleaned)
        cleaned = re.sub(r',\s*\]', ']', cleaned)
        try:
            return json.loads(cleaned)
        except Exception:
            return None

# -----------------------
# Gemini call wrapper (tries SDK then REST)
# -----------------------
def call_gemini(prompt: str):
    # Try SDK first if available
    if genai and API_KEY and MODEL:
        try:
            # Different SDK versions expose different methods; attempt common variants
            if hasattr(genai, "generate"):
                resp = genai.generate(model=MODEL, prompt=prompt)
                text = (resp.get("candidates") and resp["candidates"][0].get("content")) or getattr(resp, "text", str(resp))
                return text
            elif hasattr(genai, "GenerativeModel"):
                model_obj = genai.GenerativeModel(MODEL)
                if hasattr(model_obj, "generate_content"):
                    resp = model_obj.generate_content(prompt)
                    return getattr(resp, "text", "") or str(resp)
                elif hasattr(model_obj, "generate"):
                    resp = model_obj.generate(prompt)
                    return getattr(resp, "text", "") or str(resp)
            # fallback SDK attempt
        except Exception as e:
            print("[llm/gemini] SDK call failed:", repr(e))
            # continue to try REST below

    # REST fallback
    if API_KEY and MODEL:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateText?key={API_KEY}"
        payload = {"prompt": {"text": prompt}, "temperature": 0.0, "maxOutputTokens": 800}
        try:
            r = requests.post(url, json=payload, timeout=20)
            if r.status_code == 200:
                j = r.json()
                # Response shape varies; try to find text
                if "candidates" in j:
                    return j["candidates"][0].get("content", "")
                if "outputs" in j:
                    return j["outputs"][0].get("content", {}).get("text", "")
                return json.dumps(j)
            else:
                print("[llm/gemini] REST generate failed:", r.status_code, r.text[:400])
        except Exception as e:
            print("[llm/gemini] REST generate request error:", repr(e))

    return None

# -----------------------
# Public analyze function
# -----------------------
def analyze_email_with_gemini(subject: str, body: str):
    if not API_KEY or not MODEL:
        return None
    prompt = PROMPT_TEMPLATE.replace("<<SUBJECT>>", subject or "")
    prompt = prompt.replace("<<BODY>>", body or "")
    text = call_gemini(prompt)
    if not text:
        return None
    data = _extract_json_from_text(text)
    if data is None:
        preview = text.strip().replace("\n", " ")[:600]
        print("[llm/gemini] could not parse JSON from model output. Preview:", preview)
        return None
    return data

# Dummy fallback (safe)
def analyze_email_dummy(subject: str, body: str) -> dict:
    text = (subject or "") + " " + (body or "")
    t = text.lower()
    if any(k in t for k in ("deadline", "due", "submit", "submission")):
        return {
            "category": "Deadline",
            "summary": subject or "Deadline found",
            "tasks": ["Submit the item mentioned in the email"],
            "deadlines": ["2025-12-07"],
            "importance": "High"
        }
    if any(k in t for k in ("meet", "meeting", "call", "zoom")):
        return {
            "category": "Meeting",
            "summary": subject or "Meeting invitation",
            "tasks": ["Attend/confirm the meeting"],
            "deadlines": [],
            "importance": "Medium"
        }
    return {
        "category": "Info",
        "summary": subject or "Informational email",
        "tasks": [],
        "deadlines": [],
        "importance": "Low"
    }

def analyze_email(subject: str, body: str) -> dict:
    gemini_result = analyze_email_with_gemini(subject, body)
    if gemini_result:
        return {
            "category": gemini_result.get("category", "Other"),
            "summary": gemini_result.get("summary", "") or subject,
            "tasks": gemini_result.get("tasks", []) or [],
            "deadlines": gemini_result.get("deadlines", []) or [],
            "importance": gemini_result.get("importance", "Low")
        }
    # fallback
    return analyze_email_dummy(subject, body)
