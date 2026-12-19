"""Vietnamese number reading for TTS: on-screen text keeps digits, the voice reads words.

>>> speak("4.500 năm trước")
'bốn nghìn năm trăm năm trước'
>>> speak("cách 7 km, dốc 20%")
'cách bảy ki lô mét, dốc hai mươi phần trăm'
"""
from __future__ import annotations

import re

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
UNITS = {"km": "ki lô mét", "m": "mét", "cm": "xen ti mét", "mm": "mi li mét", "ha": "héc ta",
         "kg": "ki lô gam", "%": "phần trăm", "°c": "độ xê", "km²": "ki lô mét vuông", "m²": "mét vuông"}


def _three(n: int, full: bool) -> str:
    """Read 0..999. `full` = there is a higher group, so 'không trăm' / 'lẻ' must be spoken."""
    h, t, u = n // 100, (n // 10) % 10, n % 10
    out = []
    if h or full:
        out += [DIGITS[h], "trăm"]
    if t == 0:
        if u and (h or full):
            out.append("lẻ")
    elif t == 1:
        out.append("mười")
    else:
        out += [DIGITS[t], "mươi"]
    if u:
        if u == 1 and t >= 2:
            out.append("mốt")
        elif u == 5 and t >= 1:
            out.append("lăm")
        elif u == 4 and t >= 2:
            out.append("tư")
        else:
            out.append(DIGITS[u])
    return " ".join(out)


def read_int(n: int) -> str:
    if n == 0:
        return "không"
    if n < 0:
        return "âm " + read_int(-n)
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    names = ["", "nghìn", "triệu", "tỷ"]
    parts = []
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g == 0:
            continue
        full = i < len(groups) - 1
        parts.append(_three(g, full))
        if names[i]:
            parts.append(names[i])
    return " ".join(parts).replace("  ", " ").strip()


def read_number(tok: str) -> str:
    """'4.500' → thousands; '7,5' → decimal (Vietnamese comma)."""
    if "," in tok:
        a, b = tok.split(",", 1)
        return read_int(int(a.replace(".", ""))) + " phẩy " + " ".join(DIGITS[int(c)] for c in b) \
            if len(b) > 1 else read_int(int(a.replace(".", ""))) + " phẩy " + read_int(int(b))
    return read_int(int(tok.replace(".", "")))


_NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"


def speak(text: str) -> str:
    s = text
    # fraction 1/15 → một phần mười lăm
    s = re.sub(r"\b(\d+)/(\d+)\b", lambda m: f"{read_int(int(m.group(1)))} phần {read_int(int(m.group(2)))}", s)
    # ranges 2–3, 2-3 → hai đến ba
    s = re.sub(rf"({_NUM})\s*[–-]\s*({_NUM})", lambda m: f"{read_number(m.group(1))} đến {read_number(m.group(2))}", s)
    # number + unit
    def unit(m):
        u = UNITS.get(m.group(2).lower(), m.group(2))
        return f"{read_number(m.group(1))} {u}"
    s = re.sub(rf"({_NUM})\s*(km²|m²|km|cm|mm|ha|kg|m|%|°C)(?![\wÀ-ỹ])", unit, s, flags=re.I)
    # plain numbers
    s = re.sub(_NUM, lambda m: read_number(m.group(0)), s)
    s = s.replace("#", "số ").replace("≈", "khoảng").replace("~", "khoảng ")
    return re.sub(r"\s+", " ", s).strip()


if __name__ == "__main__":
    for t in ["4.500 năm trước", "Năm 2013", "cách 7 km", "dốc từ 20% trở lên", "khoảng 1/15 của 1 độ",
              "2 đến 3 tấn", "1.600 đến 2.000 người", "7 cm, 230 mét", "rộng hơn 7 héc-ta", "năm thứ 27",
              "khoảng 8.000 năm", "2–3 tấn", "khoảng 130 mỏ neo", "1988", "146 mét", "84 điểm", "21", "105", "1005"]:
        print(t, "→", speak(t))
