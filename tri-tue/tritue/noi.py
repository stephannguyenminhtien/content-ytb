"""Nối vào hệ thống: chép tệp xuất vào đúng một thư mục trên NAS để writer trên Mac mini đọc."""
# @spec FR-107, NFR-101
from __future__ import annotations

import shutil
from pathlib import Path

THU_MUC_NOI = ("00_TRI_NAO", "Tu-duy")
TEP_CO_DINH = ("TU-DUY.md", "goi-y-writer.txt", "goi-y-de-tai.txt", "SO-TAY-WRITER.md")
MAU_TEP = "goi-y-writer-*.txt"


def dich_noi(du_lieu: Path) -> Path:
    return du_lieu.joinpath(*THU_MUC_NOI)


def kiem_dich(du_lieu: Path, dich: Path) -> None:
    """Chỉ cho ghi vào đúng `<du_lieu>/00_TRI_NAO/Tu-duy`."""
    if dich.resolve() != dich_noi(du_lieu).resolve():
        raise ValueError(f"Chỉ được ghi vào {dich_noi(du_lieu)}, không ghi vào {dich}.")


def tep_can_noi(dau_ra: Path) -> list[Path]:
    tep = [dau_ra / t for t in TEP_CO_DINH if (dau_ra / t).is_file()]
    return tep + sorted(dau_ra.glob(MAU_TEP))


def noi(du_lieu: Path, dau_ra: Path, thu: bool = False, dich: Path | None = None) -> list[Path]:
    dich = dich or dich_noi(du_lieu)
    kiem_dich(du_lieu, dich)
    nguon = tep_can_noi(dau_ra)
    if not nguon:
        raise FileNotFoundError(f"Chưa có tệp xuất trong {dau_ra}; chạy `python -m tritue hoc` trước.")
    da_chep: list[Path] = []
    if not thu:
        dich.mkdir(parents=True, exist_ok=True)
    for t in nguon:
        dt = dich / t.name
        if not thu:
            tam = dt.with_name(dt.name + ".tmp")
            shutil.copyfile(t, tam)
            tam.replace(dt)
        da_chep.append(dt)
    return da_chep
