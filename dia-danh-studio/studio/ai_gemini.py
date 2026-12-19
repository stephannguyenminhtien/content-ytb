"""Gemini API backend (Google AI Studio key in .env: GEMINI_API_KEY). Same two calls as studio/ai.py:

ask_json(...)           -> dict matching the JSON schema (structured output)
research_with_web(...)  -> (notes, sources) using Grounding with Google Search

Model ids change often, so by default the newest stable (non-preview) model is picked at run time from
models.list: a "pro" model for research + script, a "flash" model for planning. Override in settings.yaml:
  ai: {provider: gemini, gemini_model: <id>, gemini_fast_model: <id>}
"""
from __future__ import annotations

import json
import os
import re
import time

import requests

from .common import load_settings, log

API = "https://generativelanguage.googleapis.com/v1beta"
_MODELS: dict[str, str] = {}
_BAD = ("preview", "exp", "live", "tts", "image", "embedding", "aqa", "audio", "vision", "thinking", "learnlm",
        "gemma", "lite", "robotics", "computer", "native")


def _key() -> str:
    k = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not k:
        raise SystemExit("Chưa có GEMINI_API_KEY trong .env")
    return k


def _version(name: str) -> tuple:
    nums = re.findall(r"(\d+(?:\.\d+)?)", name.split("/")[-1])
    return tuple(float(n) for n in nums[:1]) or (0.0,)


def pick_model(kind: str) -> str:
    """kind: 'pro' (research/script) or 'flash' (planning). Settings override wins."""
    s = load_settings()["ai"]
    override = s.get("gemini_model" if kind == "pro" else "gemini_fast_model")
    if override:
        return override
    if kind in _MODELS:
        return _MODELS[kind]
    r = requests.get(f"{API}/models", params={"pageSize": 200}, headers={"x-goog-api-key": _key()}, timeout=30)
    r.raise_for_status()
    names = [m["name"].split("/")[-1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    alias = f"gemini-{kind}-latest"  # Google's own alias for the newest model of the tier
    if alias in names:
        _MODELS[kind] = alias
        log(f"Gemini: dùng model {alias} cho bước {kind}")
        return alias
    stable = [n for n in names if n.startswith("gemini") and not any(b in n for b in _BAD)]
    want = [n for n in stable if kind in n] or stable
    if not want:
        raise RuntimeError("Không tìm thấy model Gemini phù hợp trong models.list")
    best = sorted(want, key=lambda n: (_version(n), "latest" not in n, -len(n)))[-1]
    _MODELS[kind] = best
    log(f"Gemini: dùng model {best} cho bước {kind}")
    return best


FALLBACK = {"pro": ["gemini-pro-latest", "gemini-3.5-flash", "gemini-3.8-flash", "gemini-flash-latest", "gemini-3.5-flash-lite",
                    "gemini-3.1-flash-lite"],
            "flash": ["gemini-3.5-flash", "gemini-3.8-flash", "gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]}


def _post_any(kind: str, body: dict) -> tuple[dict, str]:
    """Try the picked model, then the fallbacks: a free-tier key often has no quota for 'pro' (429) and old
    models return 404 for new users."""
    first = pick_model(kind)
    tried = []
    for model in [first] + [m for m in FALLBACK[kind] if m != first]:
        tried.append(model)
        try:
            return _post(model, body), model
        except RuntimeError as e:
            msg = str(e)
            if any(x in msg for x in ("lỗi 404", "lỗi 429", "lỗi 403", "lỗi 503", "hết lượt")):
                log(f"Gemini {model} không dùng được ({msg[:60]}…), thử model khác")
                continue
            raise
    raise RuntimeError(f"Gemini: không model nào dùng được ({', '.join(tried)})")


def _post(model: str, body: dict, tries: int = 3) -> dict:
    for attempt in range(tries):
        try:
            r = requests.post(f"{API}/models/{model}:generateContent", headers={"x-goog-api-key": _key()}, json=body,
                              timeout=(20, 420))
        except requests.RequestException as e:
            if attempt < tries - 1:
                log(f"Gemini {model} không phản hồi ({type(e).__name__}), thử lại")
                time.sleep(20 * (attempt + 1))
                continue
            raise RuntimeError(f"Gemini lỗi 503: không phản hồi ({type(e).__name__})") from e
        quota = r.status_code == 429 and "quota" in r.text.lower()
        if r.status_code in (429, 500, 503) and not quota and attempt < tries - 1:
            wait = 15 * (attempt + 1)
            log(f"Gemini {r.status_code}, chờ {wait} giây rồi thử lại")
            time.sleep(wait)
            continue
        if r.status_code != 200:
            raise RuntimeError(f"Gemini lỗi {r.status_code}: {r.text[:300]}")
        return r.json()
    raise RuntimeError("Gemini: hết lượt thử lại")


def _text(resp: dict) -> str:
    cands = resp.get("candidates") or []
    if not cands:
        raise RuntimeError(f"Gemini không trả kết quả: {json.dumps(resp.get('promptFeedback', {}))[:300]}")
    c = cands[0]
    if c.get("finishReason") in ("SAFETY", "RECITATION", "PROHIBITED_CONTENT", "BLOCKLIST"):
        raise RuntimeError(f"Gemini từ chối ({c.get('finishReason')}). Đổi chủ đề hoặc góc nhìn.")
    if c.get("finishReason") == "MAX_TOKENS":
        raise RuntimeError("Kết quả Gemini bị cắt vì vượt giới hạn độ dài.")
    return "".join(p.get("text", "") for p in c.get("content", {}).get("parts", []))


def _usage(resp: dict, model: str) -> None:
    u = resp.get("usageMetadata", {})
    log(f"Gemini {model}: in={u.get('promptTokenCount', 0)} out={u.get('candidatesTokenCount', 0)} "
        f"cache_read={u.get('cachedContentTokenCount', 0)}")


def _clean_schema(schema):
    """Gemini's responseJsonSchema accepts standard JSON Schema; drop keys it may reject."""
    if isinstance(schema, dict):
        return {k: _clean_schema(v) for k, v in schema.items() if k not in ("additionalProperties", "$schema")}
    if isinstance(schema, list):
        return [_clean_schema(x) for x in schema]
    return schema


def local_only() -> bool:
    """anh 17/12: đội viết chạy bằng mô hình ngay trên máy (Ollama), không phụ thuộc dịch vụ hay token AI bên ngoài.
    Bật bằng biến môi trường AI_LOCAL=1 (tools/dich_vu.sh đặt cho đội viết) hoặc settings.yaml ai.provider: local."""
    if os.environ.get("AI_LOCAL", "") == "1":
        return True
    try:
        return load_settings()["ai"].get("provider") == "local"
    except Exception:  # noqa: BLE001
        return False


def _best_local() -> str:
    """Writer model. 18/12: qwen3:8b first. The Zalo bot also uses qwen3:8b; with 14b loaded too the 24 GB Mac swaps
    models, writer calls passed 30 minutes and the bot's 75 s replies failed. LOCAL_MODEL=qwen3:14b to try the bigger one."""
    try:
        names = {m["name"] for m in requests.get("http://127.0.0.1:11434/api/tags", timeout=10).json().get("models", [])}
    except Exception:  # noqa: BLE001
        names = set()
    return next((m for m in ("qwen3:8b", "qwen3:14b") if m in names), "qwen3:8b")


def ask_local(system: str, user: str, schema: dict, max_tokens: int = 16000) -> dict:
    """Free fallback when every Gemini model is out of quota: a model already installed in Ollama on this Mac.
    No Claude, no paid API. Slower and weaker than Gemini; the storyboard gate still judges the result."""
    import os
    import requests
    model = os.environ.get("LOCAL_MODEL") or _best_local()
    ctx = int(os.environ.get("LOCAL_CTX", "32768"))
    room = max(8000, int((ctx - max_tokens) * 3.2) - len(system))  # ~3.2 chars per token; keep room for the answer
    if len(user) > room:
        user = user[:room] + "\n[...research notes cut to fit the local model...]"
    # 18/12: qwen3:8b sometimes loops until num_predict and the JSON is cut off ("Unterminated string").
    # Retry cooler and with a repeat penalty before giving the topic up.
    tries = [{"temperature": 0.7}, {"temperature": 0.4, "repeat_penalty": 1.15, "repeat_last_n": 256},
             {"temperature": 0.2, "repeat_penalty": 1.25, "repeat_last_n": 512}]
    err: Exception | None = None
    for k, extra in enumerate(tries, 1):
        r = requests.post("http://127.0.0.1:11434/api/chat", timeout=3600, json={
            "model": model, "stream": False, "format": _clean_schema(schema), "think": False,
            "options": {"num_ctx": ctx, "num_predict": max_tokens, **extra},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        r.raise_for_status()
        text = r.json()["message"]["content"]
        print(f"[studio] máy cục bộ {model}: trả {len(text)} ký tự (lần {k})", flush=True)
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            err = e
            print(f"[studio] máy cục bộ: JSON hỏng ({e}), thử lại nhiệt độ thấp hơn", flush=True)
    raise err


def ask_json(kind: str, system: str, user: str, schema: dict, max_tokens: int = 32000) -> dict:
    if local_only():
        return ask_local(system, user, schema, min(max_tokens, 16000))
    try:
        return _ask_json_gemini(kind, system, user, schema, max_tokens)
    except RuntimeError as e:
        if "không model nào dùng được" not in str(e) and "429" not in str(e) and "hết lượt" not in str(e):
            raise
        print(f"[studio] Gemini hết lượt, chuyển sang máy cục bộ: {str(e)[:80]}", flush=True)
        return ask_local(system, user, schema, min(max_tokens, 16000))


def _ask_json_gemini(kind: str, system: str, user: str, schema: dict, max_tokens: int = 32000) -> dict:
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": _clean_schema(schema),
                             "maxOutputTokens": max_tokens, "temperature": 0.7},
    }
    model = pick_model(kind)
    try:
        resp, model = _post_any(kind, body)
    except RuntimeError as e:  # older API versions: fall back to schema-in-prompt
        if "responseJsonSchema" not in str(e) and "Unknown name" not in str(e):
            raise
        body["generationConfig"].pop("responseJsonSchema")
        body["contents"][0]["parts"][0]["text"] += "\n\nReturn ONLY JSON valid for this JSON Schema:\n" + json.dumps(schema)
        resp = _post(model, body)
    _usage(resp, model)
    text = _text(resp).strip()
    text = re.sub(r"^```(?:json)?|```$", "", text).strip()
    return json.loads(text)


def _resolve(url: str) -> str:
    """Grounding links are Google redirect URLs: follow them once to keep the real source address."""
    if "grounding-api-redirect" not in url:
        return url
    try:
        r = requests.head(url, allow_redirects=True, timeout=15)
        return r.url or url
    except requests.RequestException:
        return url


def research_with_web(kind: str, system: str, user: str, max_searches: int) -> tuple[str, list[dict]]:
    if local_only():  # callers fall back to free sources (Wikipedia, official site, Wikivoyage) on RuntimeError
        raise RuntimeError("Gemini: chế độ máy cục bộ, không tìm web bằng AI")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user + f"\n\n(Use at most {max_searches} searches.)"}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"maxOutputTokens": 32000, "temperature": 0.3},
    }
    resp, model = _post_any(kind, body)
    _usage(resp, model)
    notes = _text(resp)
    meta = (resp.get("candidates") or [{}])[0].get("groundingMetadata", {})
    sources, seen = [], set()
    for ch in meta.get("groundingChunks", []):
        web = ch.get("web") or {}
        url = _resolve(web.get("uri", ""))
        if url and url not in seen:
            seen.add(url)
            sources.append({"url": url, "title": web.get("title", ""), "cited_text": ""})
    return notes, sources


def ask_json_image(kind: str, system: str, user: str, schema: dict, image_path, max_side: int = 1600,
                   max_tokens: int = 24000) -> dict:
    """Same as ask_json, with one JPEG image (downscaled) attached. Used for the free picture review."""
    import base64
    import io
    from PIL import Image
    img = Image.open(image_path).convert("RGB")
    img.thumbnail((max_side, max_side * 6))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=72)
    if local_only():
        r = requests.post("http://127.0.0.1:11434/api/chat", timeout=3600, json={
            "model": os.environ.get("LOCAL_VISION_MODEL", "gemma3:latest"), "stream": False,
            "format": _clean_schema(schema), "options": {"temperature": 0.2, "num_ctx": 16384},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user, "images": [base64.b64encode(buf.getvalue()).decode()]}]})
        r.raise_for_status()
        return json.loads(r.json()["message"]["content"])
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [
            {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}},
            {"text": user}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": _clean_schema(schema),
                             "maxOutputTokens": max_tokens, "temperature": 0.2},
    }
    resp, model = _post_any("flash", body)
    _usage(resp, model)
    text = re.sub(r"^```(?:json)?|```$", "", _text(resp).strip()).strip()
    return json.loads(text)
