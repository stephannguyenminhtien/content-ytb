"""Thu thập kết quả sản xuất ở chế độ chỉ đọc."""
# @spec FR-001, NFR-004
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

THU_MUC_DA_DUNG = Path("06_DU_LIEU") / "kich-ban-da-dung"
THU_MUC_TAM_DUNG = Path("06_DU_LIEU") / "kich-ban-tam-dung"
TEP_BAO_CAO = Path("05_DAU_RA") / "BAO-CAO.md"
DUOI_LY_DO = ".LY-DO.txt"


@dataclass
class BanGhi:
    ma: str
    nguon: str  # "da-dung" | "tam-dung"
    kich_ban: dict | None = None
    ly_do: str = ""
    ket_luan_bao_cao: str = ""
    thu_muc_tap: str = ""


@dataclass
class KetQuaThuThap:
    ban_ghi: list[BanGhi] = field(default_factory=list)
    dong_bao_cao: dict[str, str] = field(default_factory=dict)  # tên thư mục tập -> kết luận
    loi: list[str] = field(default_factory=list)


def _doc_json(tep: Path, loi: list[str]) -> dict | None:
    try:
        du_lieu = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        loi.append(f"{tep.name}: không đọc được JSON ({exc.__class__.__name__})")
        return None
    if not isinstance(du_lieu, dict) or not isinstance(du_lieu.get("segments"), list):
        loi.append(f"{tep.name}: thiếu 'segments', bỏ qua")
        return None
    return du_lieu


def _ten_thu_muc(o: str) -> str:
    """Lấy tên thư mục tập cuối cùng từ một đường dẫn, bỏ ghi chú trong ngoặc."""
    o = re.sub(r"\(.*?\)", "", o).strip().strip("`").rstrip("/")
    return o.replace("\\", "/").split("/")[-1].strip() if o else ""


def doc_bao_cao(tep: Path, loi: list[str]) -> dict[str, str]:
    """Đọc bảng BAO-CAO.md: | Lúc | Tập | Dài | Âm thanh | Hình | Kết luận | Thư mục |."""
    ket_qua: dict[str, str] = {}
    try:
        dong = tep.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        loi.append(f"{tep.name}: không đọc được ({exc.__class__.__name__})")
        return ket_qua
    for d in dong:
        d = d.strip()
        if not d.startswith("|") or set(d) <= set("|-: "):
            continue
        cot = [c.strip() for c in d.strip("|").split("|")]
        if len(cot) < 7 or cot[0].lower().startswith("lúc"):
            continue
        ten = _ten_thu_muc(cot[-1])
        if ten:
            ket_luan = cot[-2].replace("*", "").strip()
            am_thanh = cot[3].strip() if len(cot) >= 7 else ""
            if am_thanh and am_thanh != "-":
                ket_luan += f" (âm thanh {am_thanh})"
            ket_qua[ten] = ket_luan  # dòng sau ghi đè dòng trước: lấy kết luận mới nhất
    return ket_qua


def thu_thap(goc_du_lieu: Path) -> KetQuaThuThap:
    """FR-001: đọc kịch bản đã dựng, kịch bản tạm dừng + lý do, và BAO-CAO.md. Không ghi gì vào goc_du_lieu."""
    goc_du_lieu = Path(goc_du_lieu)
    if not goc_du_lieu.is_dir():
        raise FileNotFoundError(f"Không truy cập được thư mục dữ liệu: {goc_du_lieu}")
    kq = KetQuaThuThap()
    tep_bao_cao = goc_du_lieu / TEP_BAO_CAO
    if tep_bao_cao.is_file():
        kq.dong_bao_cao = doc_bao_cao(tep_bao_cao, kq.loi)

    theo_ma: dict[str, BanGhi] = {}

    tam_dung = goc_du_lieu / THU_MUC_TAM_DUNG
    if tam_dung.is_dir():
        for tep in sorted(tam_dung.iterdir()):
            if tep.suffix == ".json" and tep.is_file():
                kb = _doc_json(tep, kq.loi)
                if kb is not None:
                    theo_ma[tep.stem] = BanGhi(ma=tep.stem, nguon="tam-dung", kich_ban=kb)
        for tep in sorted(tam_dung.iterdir()):
            if tep.name.endswith(DUOI_LY_DO):
                ma = tep.name[: -len(DUOI_LY_DO)]
                try:
                    ly_do = tep.read_text(encoding="utf-8", errors="replace").strip()
                except OSError as exc:
                    kq.loi.append(f"{tep.name}: không đọc được ({exc.__class__.__name__})")
                    continue
                ban_ghi = theo_ma.setdefault(ma, BanGhi(ma=ma, nguon="tam-dung"))
                ban_ghi.ly_do = ly_do

    da_dung = goc_du_lieu / THU_MUC_DA_DUNG
    if da_dung.is_dir():
        for tep in sorted(da_dung.glob("*.json")):
            kb = _doc_json(tep, kq.loi)
            if kb is None:
                continue
            # Cùng mã ở cả hai nơi: bản đã dựng là bước sau cùng nên được ưu tiên.
            theo_ma[tep.stem] = BanGhi(ma=tep.stem, nguon="da-dung", kich_ban=kb)

    for ban_ghi in theo_ma.values():
        meta = (ban_ghi.kich_ban or {}).get("meta") or {}
        ten = _ten_thu_muc(str(meta.get("out", "")))
        ban_ghi.thu_muc_tap = ten
        if ten and ten in kq.dong_bao_cao:
            ban_ghi.ket_luan_bao_cao = kq.dong_bao_cao[ten]

    kq.ban_ghi = sorted(theo_ma.values(), key=lambda b: b.ma)
    return kq
