"""Thin wrapper around the Anthropic Python SDK (Claude API), with an optional Gemini backend.

settings.yaml ai.provider: claude | gemini | auto (auto = Claude if ANTHROPIC_API_KEY is set, else Gemini
if GEMINI_API_KEY is set).
"""
from __future__ import annotations

import json
import os

from .common import load_settings, log

FALLBACK_BETA = "server-side-fallback-2026-07-01"


def _client():
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise SystemExit("Chưa cài thư viện: pip install -r requirements.txt") from e
    if not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        log("Chưa thấy ANTHROPIC_API_KEY trong .env — thử dùng phiên đăng nhập `ant auth login` nếu có.")
    return anthropic.Anthropic(max_retries=3, timeout=900)


def _create(client, **kwargs):
    """Call messages API; add server-side refusal fallback when enabled."""
    settings = load_settings()["ai"]
    if settings.get("refusal_fallback", True):
        with client.beta.messages.stream(
            betas=[FALLBACK_BETA], fallbacks="default", **kwargs
        ) as stream:
            return stream.get_final_message()
    with client.messages.stream(**kwargs) as stream:
        return stream.get_final_message()


def _check(resp) -> None:
    if resp.stop_reason == "refusal":
        raise RuntimeError("Model từ chối yêu cầu này (refusal). Đổi chủ đề hoặc góc nhìn.")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Kết quả bị cắt vì vượt max_tokens.")


def provider() -> str:
    p = load_settings()["ai"].get("provider", "auto")
    if p != "auto":
        return p
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return "claude"
    return "gemini" if (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")) else "claude"


def _kind(model: str) -> str:
    """Map the Claude model setting of a step to a Gemini tier (planning = flash, the rest = pro)."""
    return "flash" if model == load_settings()["ai"].get("plan_model") and "haiku" in model else "pro"


def ask_json(model: str, system: str, user: str, schema: dict, max_tokens: int = 32000) -> dict:
    """One call that must return JSON matching `schema` (structured outputs)."""
    if provider() == "gemini":
        from . import ai_gemini
        return ai_gemini.ask_json(_kind(model), system, user, schema, max_tokens)
    s = load_settings()["ai"]
    client = _client()
    resp = _create(
        client,
        model=model,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_config={"effort": s.get("effort", "medium"),
                       "format": {"type": "json_schema", "schema": schema}},
    )
    _check(resp)
    text = next(b.text for b in resp.content if b.type == "text")
    _log_usage(resp)
    return json.loads(text)


def research_with_web(model: str, system: str, user: str, max_searches: int) -> tuple[str, list[dict]]:
    """Let Claude search the web; return (notes_text, cited_sources)."""
    if provider() == "gemini":
        from . import ai_gemini
        return ai_gemini.research_with_web("pro", system, user, max_searches)
    s = load_settings()["ai"]
    client = _client()
    messages = [{"role": "user", "content": user}]
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": max_searches}]
    resp = None
    for _ in range(6):  # handle pause_turn continuations
        resp = _create(
            client, model=model, max_tokens=32000,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages, tools=tools,
            output_config={"effort": s.get("effort", "medium")},
        )
        _log_usage(resp)
        if resp.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": resp.content})
    _check(resp)

    texts, sources, seen = [], [], set()
    for block in resp.content:
        if block.type == "text":
            texts.append(block.text)
            for c in getattr(block, "citations", None) or []:
                url = getattr(c, "url", None)
                if url and url not in seen:
                    seen.add(url)
                    sources.append({"url": url, "title": getattr(c, "title", "") or "",
                                    "cited_text": (getattr(c, "cited_text", "") or "")[:300]})
    return "".join(texts), sources


def _log_usage(resp) -> None:
    u = resp.usage
    log(f"Claude {resp.model}: in={u.input_tokens} out={u.output_tokens} "
        f"cache_read={getattr(u, 'cache_read_input_tokens', 0) or 0}")
