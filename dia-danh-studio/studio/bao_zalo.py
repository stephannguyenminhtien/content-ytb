"""Send a short Zalo message to anh through his own Zalo Bot (bot.zaloplatforms.com).

Needs ZALO_BOT_TOKEN in .env (anh saves it himself through the one-shot Tailscale page). The chat id is learned once
from the bot's updates after anh messages the bot, then kept in .env as ZALO_CHAT_ID. Without a token, or on any
error, it does nothing: a failed notification must never stop production. The token is never printed.
"""
from __future__ import annotations

import os
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
API = "https://bot-api.zaloplatforms.com/bot{token}/{method}"


def _env(key: str) -> str:
    v = os.environ.get(key, "")
    if v:
        return v
    f = ROOT / ".env"
    if f.exists():
        for ln in f.read_text().splitlines():
            if ln.startswith(key + "="):
                return ln.split("=", 1)[1].strip()
    return ""


def _chat_id(token: str) -> str:
    cid = _env("ZALO_CHAT_ID")
    if cid:
        return cid
    try:
        r = requests.post(API.format(token=token, method="getUpdates"), json={"timeout": 5}, timeout=20).json()
        res = r.get("result") or []
        items = res if isinstance(res, list) else [res]
        for u in reversed(items):
            msg = (u or {}).get("message") or {}
            cid = str((msg.get("chat") or {}).get("id") or (msg.get("from") or {}).get("id") or "")
            if cid:
                f = ROOT / ".env"
                lines = [ln for ln in f.read_text().splitlines() if not ln.startswith("ZALO_CHAT_ID=")]
                f.write_text("\n".join(lines + [f"ZALO_CHAT_ID={cid}"]) + "\n")
                os.chmod(f, 0o600)
                return cid
    except Exception:  # noqa: BLE001
        return ""
    return ""


def gui(text: str) -> bool:
    token = _env("ZALO_BOT_TOKEN")
    if not token:
        return False
    cid = _chat_id(token)
    if not cid:
        return False
    try:
        r = requests.post(API.format(token=token, method="sendMessage"), json={"chat_id": cid, "text": text[:1900]},
                          timeout=20)
        return r.ok
    except Exception:  # noqa: BLE001
        return False


if __name__ == "__main__":
    import sys
    print("gửi được" if gui(" ".join(sys.argv[1:]) or "Kênh YTB: thử báo tin Zalo") else "chưa gửi được")


def gui_tep(path, caption: str = "") -> bool:
    """Send a file (video up to at least ~17 MB tested) as a Zalo file message (sendFile, multipart)."""
    token, cid = _env("ZALO_BOT_TOKEN"), _env("ZALO_CHAT_ID")
    if not token or not cid:
        return False
    try:
        p = Path(path)
        with p.open("rb") as fh:
            r = requests.post(API.format(token=token, method="sendFile"), data={"chat_id": cid, "caption": caption[:900]},
                              files={"file": (p.name, fh, "video/mp4" if p.suffix == ".mp4" else "application/octet-stream")},
                              timeout=900)
        return r.ok and '"ok":true' in r.text
    except Exception:  # noqa: BLE001
        return False
