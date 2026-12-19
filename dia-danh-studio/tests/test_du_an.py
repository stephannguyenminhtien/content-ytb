"""Offline checks for the project settings layer of content ytb (studio/du_an.py). No keys, no network, no NAS.

1. without config/du-an.yaml the defaults are exactly the values the landmark channels ran with before
2. the checked-in config/du-an.yaml gives the same values (the running system behaves the same)
3. CONTENT_YTB_DU_AN points the core at another project: paths and thresholds follow, untouched keys keep defaults
4. no core file writes the landmark project's NAS path or Mac home in code any more
Run:  python -m tests.test_du_an
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import du_an  # noqa: E402

OLD = {"TEN": "kenh-dia-danh", "NAS_MOUNT": "/Volumes/NAS_DATA", "NAS": "/Volumes/NAS_DATA/KENH_YTB_DIA_DANH",
       "HOME": str(Path.home() / "DIA_DANH_STUDIO"),
       "LOCAL": str(Path.home() / "DIA_DANH_STUDIO" / "tam-nas" / "KENH_YTB_DIA_DANH")}
OLD_NGUONG = {"video_toi_thieu_giay": 480, "storyboard_toi_thieu_giay": 495, "tu_toi_thieu_en": 1150, "do_lon_lufs": -14}


def _values(cfg: dict) -> dict:
    return {k: str(v) for k, v in du_an._resolve(cfg).items()}


def test_defaults_match_old() -> None:
    cfg = du_an.load(Path("/nonexistent/du-an.yaml"))
    assert _values(cfg) == OLD, _values(cfg)
    assert cfg["nguong"] == OLD_NGUONG
    print("OK mặc định = giá trị cũ của kênh địa danh")


def test_checked_in_file_matches_old() -> None:
    cfg = du_an.load(ROOT / "config" / "du-an.yaml")
    assert _values(cfg) == OLD, _values(cfg)
    assert cfg["nguong"] == OLD_NGUONG
    assert du_an.loudnorm() == "loudnorm=I=-14:TP=-1.5:LRA=11"
    assert 8 * 60 + 15 == du_an.STORYBOARD_MIN_S and du_an.VIDEO_MIN_S == 480 and du_an.MIN_WORDS_EN == 1150
    print("OK config/du-an.yaml = giá trị cũ; bộ lọc loudnorm không đổi")


def test_other_project() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="du_an_test_"))
    f = tmp / "du-an.yaml"
    f.write_text("ten: thu-nghiem\nnas_root: /Volumes/NAS_DATA/CONTENT_YTB/thu-nghiem\nhome: " + str(tmp / "home") +
                 "\nlocal_standin: '{home}/tam-nas/thu-nghiem'\nnguong:\n  video_toi_thieu_giay: 30\n", encoding="utf-8")
    code = ("from studio import du_an, goc;"
            "print(du_an.TEN, du_an.NAS, du_an.LOCAL, du_an.VIDEO_MIN_S, du_an.MIN_WORDS_EN, goc.NAS, goc.LOCAL)")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True,
                         env={**os.environ, "CONTENT_YTB_DU_AN": str(f)}).stdout.split()
    assert out == ["thu-nghiem", "/Volumes/NAS_DATA/CONTENT_YTB/thu-nghiem", f"{tmp}/home/tam-nas/thu-nghiem", "30", "1150",
                   "/Volumes/NAS_DATA/CONTENT_YTB/thu-nghiem", f"{tmp}/home/tam-nas/thu-nghiem"], out
    sh = subprocess.run([sys.executable, "-m", "studio.du_an", "--sh"], cwd=ROOT, capture_output=True, text=True, check=True,
                        env={**os.environ, "CONTENT_YTB_DU_AN": str(f)}).stdout
    assert "CY_NAS=/Volumes/NAS_DATA/CONTENT_YTB/thu-nghiem" in sh, sh
    print("OK CONTENT_YTB_DU_AN trỏ lõi sang dự án khác (Python và shell)")


def test_no_hardcoded_paths() -> None:
    # Allowed: docs/comments, theo_doi.py fallback (launchd python may lack PyYAML), dich_vu.sh install path + fallback,
    # per-episode scripts soan_*.py, the macOS plist written for the Mac mini.
    bad = []
    pat = re.compile(r'Path\("/Volumes|"/Volumes/|Path\.home\(\) / "DIA_DANH_STUDIO"|DIA_DANH_STUDIO/_')
    for f in sorted((ROOT / "studio").glob("*.py")) + sorted((ROOT / "tools").glob("*.py")):
        if f.name.startswith("soan_") or f.name in ("du_an.py", "theo_doi.py"):
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if pat.search(line) and not line.lstrip().startswith("#"):
                bad.append(f"{f.name}:{i}: {line.strip()[:90]}")
    assert not bad, "\n".join(bad)
    print("OK không còn đường dẫn NAS / ~/DIA_DANH_STUDIO viết cứng trong lõi")


def main() -> None:
    test_defaults_match_old()
    test_checked_in_file_matches_old()
    test_other_project()
    test_no_hardcoded_paths()


if __name__ == "__main__":
    main()
