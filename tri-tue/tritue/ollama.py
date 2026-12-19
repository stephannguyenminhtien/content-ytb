"""Gọi Ollama tùy chọn để viết lại câu chữ bài học; luôn có phương án tất định."""
# @spec FR-008
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request


def viet_lai(van_ban: str, cau_hinh_ollama: dict, nhat_ky: list[str]) -> str:
    """Trả văn bản đã viết lại, hoặc nguyên văn khi Ollama tắt/lỗi/quá giờ (ghi lý do vào nhat_ky)."""
    if not cau_hinh_ollama.get("bat"):
        return van_ban
    url = str(cau_hinh_ollama.get("url", "")).rstrip("/") + "/api/generate"
    lenh = (
        "Viết lại các bài học sau cho writer kịch bản YouTube, tiếng Việt, ngắn gọn, mỗi dòng một ý, "
        "giữ nguyên mọi con số và ngưỡng, không thêm ý mới:\n\n" + van_ban
    )
    du_lieu = json.dumps({"model": cau_hinh_ollama.get("model", "qwen3:8b"), "prompt": lenh, "stream": False}).encode("utf-8")
    yeu_cau = urllib.request.Request(url, data=du_lieu, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(yeu_cau, timeout=float(cau_hinh_ollama.get("gioi_han_giay", 20))) as phan_hoi:
            tra_ve = json.loads(phan_hoi.read().decode("utf-8")).get("response", "").strip()
    except (urllib.error.URLError, OSError, TimeoutError, ValueError) as exc:
        nhat_ky.append(f"Bỏ qua Ollama ({url}): {exc.__class__.__name__}: {exc}")
        return van_ban
    tra_ve = re.sub(r"<think>.*?</think>", "", tra_ve, flags=re.S).strip()  # qwen3 có thể trả phần suy nghĩ
    if not tra_ve:
        nhat_ky.append("Bỏ qua Ollama: phản hồi rỗng")
        return van_ban
    return tra_ve
