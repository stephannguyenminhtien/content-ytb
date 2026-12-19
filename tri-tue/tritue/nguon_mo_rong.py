"""Thu thập chỉ-đọc các nguồn mở rộng: đề tài, storyboard, kịch bản bị loại, nghiên cứu, hồ sơ kênh."""
# @spec FR-101, NFR-101
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class KetQuaMoRong:
    de_tai: list[dict] = field(default_factory=list)
    storyboard: list[dict] = field(default_factory=list)
    bi_loai: list[dict] = field(default_factory=list)
    nghien_cuu: dict[str, dict] = field(default_factory=dict)
    kenh: dict[str, dict] = field(default_factory=dict)
    loi: list[str] = field(default_factory=list)


def _json(tep: Path, loi: list[str]):
    try:
        return json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        loi.append(f"Bỏ qua {tep.name}: {exc.__class__.__name__}")
        return None


def doc_ho_so_kenh(thu_muc: Path) -> dict[str, dict]:
    """Đọc `00_TRI_NAO/Kenh/Kenh-<kenh>.md`: tiền tố (frontmatter `tien-to`) và dòng Phong cách."""
    kenh: dict[str, dict] = {}
    if not thu_muc.is_dir():
        return kenh
    for tep in sorted(thu_muc.glob("Kenh-*.md")):
        van_ban = tep.read_text(encoding="utf-8", errors="replace")
        ten = tep.stem[len("Kenh-"):]
        tien_to = re.search(r"^tien-to:\s*(\S+)", van_ban, re.M)
        phong_cach = re.search(r"\*\*Phong cách:\*\*\s*(.+)", van_ban)
        kenh[ten] = {
            "tien_to": tien_to.group(1).strip() if tien_to else "",
            "phong_cach": phong_cach.group(1).strip() if phong_cach else "",
        }
    return kenh


def thu_thap_mo_rong(du_lieu: Path) -> KetQuaMoRong:
    """Chỉ đọc. Nguồn nào thiếu thì ghi nhật ký và bỏ qua. Tài liệu nghiên cứu chỉ lấy kích thước (NFR-101)."""
    kq = KetQuaMoRong()
    dl = du_lieu / "06_DU_LIEU"

    tep_de_tai = dl / "de-tai.json"
    if tep_de_tai.is_file():
        d = _json(tep_de_tai, kq.loi)
        if isinstance(d, list):
            kq.de_tai = [x for x in d if isinstance(x, dict)]
    else:
        kq.loi.append("Không có 06_DU_LIEU/de-tai.json")

    goc_sb = dl / "storyboard"
    if goc_sb.is_dir():
        for tep in sorted(goc_sb.glob("*/storyboard.json")):
            d = _json(tep, kq.loi)
            if not isinstance(d, dict) or not d.get("status"):
                if d is not None:
                    kq.loi.append(f"Bỏ qua storyboard {tep.parent.name}: thiếu status")
                continue
            kq.storyboard.append({
                "slug": tep.parent.name,
                "status": str(d["status"]).upper(),
                "fails": [str(x) for x in d.get("fails") or []],
                "minutes": d.get("minutes"),
                "video_share": d.get("video_share"),
                "people_share": d.get("people_share"),
            })
    else:
        kq.loi.append("Không có 06_DU_LIEU/storyboard")

    goc_bl = dl / "kich-ban-nap" / "bi-loai"
    if goc_bl.is_dir():
        for tep in sorted(goc_bl.glob("*.LY-DO.txt")):
            ly_do = tep.read_text(encoding="utf-8", errors="replace").strip()
            if ly_do:
                kq.bi_loai.append({"ma": tep.name[: -len(".LY-DO.txt")], "ly_do": ly_do})

    goc_nc = dl / "nghien-cuu"
    if goc_nc.is_dir():
        for noi in sorted(p for p in goc_nc.iterdir() if p.is_dir()):
            tep = [t for t in noi.glob("*.txt") if t.is_file()]
            kq.nghien_cuu[noi.name] = {"so_tep": len(tep), "so_byte": sum(t.stat().st_size for t in tep)}

    kq.kenh = doc_ho_so_kenh(du_lieu / "00_TRI_NAO" / "Kenh")
    if not kq.kenh:
        kq.loi.append("Không có hồ sơ kênh trong 00_TRI_NAO/Kenh")
    return kq
