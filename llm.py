"""One interface for the three judge models: Gemini, ChatGPT (OpenAI) and Claude (Anthropic)."""
import json, os, re, urllib.error, urllib.request
import gemini_client as G

PROVIDERS = {  # name: (key variable, model variable, default model)
    "Gemini": ("GEMINI_API_KEY", "GEMINI_MODEL", G.DEFAULT_MODEL),
    "ChatGPT": ("OPENAI_API_KEY", "OPENAI_MODEL", "gpt-4o-mini"),
    "Claude": ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "claude-sonnet-5-6"),
}
URLS = {"ChatGPT": "https://api.openai.com/v1/chat/completions", "Claude": "https://api.anthropic.com/v1/messages"}

def conf(name, default=""):
    if os.getenv(name):
        return os.environ[name]
    try:
        import streamlit as st
        return str(st.secrets[name])
    except Exception:
        return default

def normalize_url(provider, url):
    u = (url or "").strip().rstrip("/")
    if not u:
        return u
    if provider != "Claude" and u.endswith("/v1"):
        u += "/chat/completions"
    return u

def post(url, headers, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='ignore')[:200]}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Could not reach endpoint: {e.reason}")
    except json.JSONDecodeError:
        raise RuntimeError("Endpoint returned non-JSON data. Check the API URL.")

def chat(provider, url, key, model, user, system=""):
    url = normalize_url(provider, url)
    if not url.startswith(("http://", "https://")):
        raise ValueError("API Endpoint must start with http:// or https://")
    if not (model or "").strip():
        raise ValueError("Model name is required.")
    msgs = [{"role": "user", "content": user}]
    if provider == "Claude":
        body = {"model": model.strip(), "max_tokens": 2000, "messages": msgs}
        if system: body["system"] = system
        d = post(url, {"x-api-key": key, "anthropic-version": "2023-06-01"}, body)
        return "".join(b.get("text", "") for b in d.get("content", []))
    if system: msgs.insert(0, {"role": "system", "content": system})
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    d = post(url, headers, {"model": model.strip(), "messages": msgs})
    try:
        return d["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Unexpected response format from endpoint (expected OpenAI chat completions JSON).")

def get_api_status():
    p = conf("JUDGE_PROVIDER", "Gemini")
    if p == "Gemini" or p not in PROVIDERS:
        return dict(G.get_api_status(), provider="Gemini")
    key, var, default = PROVIDERS[p]
    ready = bool(conf(key))
    return {"provider": p, "ready": ready, "model": conf(var, default), "mode": f"Live {p}" if ready else "Offline",
            "reason": "Key configured." if ready else f"No {key} found."}

def _generate(system_instruction, user_prompt):
    s = get_api_status(); p, model = s["provider"], s["model"]
    try:
        out = chat(p, URLS[p], conf(PROVIDERS[p][0]), model, user_prompt, system_instruction)
        return out, None, model
    except Exception as e:
        return None, f"{p} request failed: {e}", model

def generate_text(**kw):
    if get_api_status()["provider"] == "Gemini":
        return G.generate_text(**kw)
    return _generate(kw["system_instruction"], kw["user_prompt"])

def generate_json(**kw):
    if get_api_status()["provider"] == "Gemini":
        return G.generate_json(**kw)
    out, err, model = _generate(kw["system_instruction"], kw["user_prompt"])
    m = re.search(r"\{.*\}", out or "", re.S)
    return (m[0] if m else out), err, model
