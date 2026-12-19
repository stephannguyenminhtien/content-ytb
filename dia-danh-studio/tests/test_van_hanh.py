"""Offline checks for the operating pipeline (no keys, no network, no NAS, never touches the live data).

1. studio.goc falls back to the local stand-in when the NAS is missing, and uses the NAS when it is there
2. service scripts parse (bash -n)
3. the launchd template renders into valid plists for every team (plutil, macOS only)
4. .gitignore keeps keys, NAS links, media and music credits out of Git
5. the core-rules checker (tools/kiem_quy_tac.py) flags a broken fake NAS tree and passes a clean one
6. channel list in config/quy-tac.yaml matches tools/day_chuyen.py CHANNELS
Run:  python -m tests.test_van_hanh
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
from studio import goc as G  # noqa: E402


def test_goc_fallback() -> None:
    # anh 17/12 18:33: data lives on the NAS only. NAS down and no approval → stay on the NAS (teams wait), never
    # move to the Mac on our own. The Mac stand-in is used only when anh approved it (data/ points into LOCAL).
    tmp = Path(tempfile.mkdtemp(prefix="goc_test_"))
    old = G.NAS, G.LOCAL
    try:
        G.NAS, G.LOCAL = tmp / "nas-missing", tmp / "local"
        assert not G.nas_ok(timeout=5)
        assert G.goc() == G.NAS, "NAS down without approval must not switch to the Mac"
        assert not G.LOCAL.exists(), "local stand-in created without approval"
        (G.NAS / "07_NHAT_KY").mkdir(parents=True)
        assert G.goc() == G.NAS
    finally:
        G.NAS, G.LOCAL = old
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK goc: NAS missing → stays on NAS (waits for anh), NAS back → NAS")


def test_scripts_parse() -> None:
    scripts = [ROOT / "tools" / "dich_vu.sh", ROOT / "noi-nas.sh", ROOT / "chay.sh",
               REPO / "van-hanh" / "khoi-dong.sh", REPO / "van-hanh" / "KHOI-DONG-KENH-YTB.command",
               REPO / "van-hanh" / "launchd" / "cai-launchd.sh"]
    for s in scripts:
        r = subprocess.run(["bash", "-n", str(s)], capture_output=True, text=True)
        assert r.returncode == 0, f"{s.name}: {r.stderr}"
    print(f"OK bash -n: {len(scripts)} scripts")


def test_launchd_template() -> None:
    tpl = (REPO / "van-hanh" / "launchd" / "vn.contentytb.diadanh.VAI.plist.mau").read_text(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="plist_test_"))
    try:
        for role in ("writer", "fetcher", "builder", "fixer", "xem", "bot"):
            p = tmp / f"vn.contentytb.diadanh.{role}.plist"
            p.write_text(tpl.replace("__VAI__", role).replace("__APP__", "/x/app").replace("__LOGS__", "/x/logs"),
                         encoding="utf-8")
            assert "__" not in p.read_text(encoding="utf-8").split("-->", 1)[1], "placeholder left"
            if shutil.which("plutil"):
                r = subprocess.run(["plutil", "-lint", "-s", str(p)], capture_output=True, text=True)
                assert r.returncode == 0, r.stdout + r.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK launchd: 6 plists render" + (" and lint" if shutil.which("plutil") else ""))


def test_gitignore_guards() -> None:
    must_ignore = ["dia-danh-studio/.env", "dia-danh-studio/data", "dia-danh-studio/output",
                   "dia-danh-studio/assets/music/calm/x.mp3", "dia-danh-studio/assets/music/GHI-CONG-NHAC.txt",
                   "dia-danh-studio/video.mp4", "khoa-pexels.txt", "dia-danh-studio/.venv/bin/python"]
    if not (REPO / ".git").exists():
        print("SKIP gitignore: not a git checkout")
        return
    r = subprocess.run(["git", "check-ignore", "--no-index", *must_ignore], cwd=REPO, capture_output=True, text=True)
    ignored = set(r.stdout.split())
    missing = [p for p in must_ignore if p not in ignored]
    assert not missing, f"not ignored: {missing}"
    r = subprocess.run(["git", "check-ignore", "--no-index", "dia-danh-studio/.env.example"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 1, ".env.example must stay tracked"
    print(f"OK gitignore: {len(must_ignore)} secret/media paths blocked, .env.example kept")


def _fake_tree(root: Path, good: bool) -> None:
    import json
    for d in ("02_NHAC_NEN", "05_DAU_RA/KENH/worth-it", "06_DU_LIEU/kich-ban-ra-soat", "06_DU_LIEU/kich-ban-cho",
              "06_DU_LIEU/kich-ban-tam-dung", "06_DU_LIEU/kich-ban-da-dung", "06_DU_LIEU/cache", "07_NHAT_KY"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "02_NHAC_NEN" / "calm").mkdir()
    (root / "02_NHAC_NEN" / "calm" / "a.mp3").write_bytes(b"x")
    (root / "02_NHAC_NEN" / "GHI-CONG-NHAC.txt").write_text("calm/a.mp3 | \"A\" by B | CC0 | https://x.org/a\n" if good else
                                                     "calm/a.mp3 | \"A\" by B | CC BY 3.0 | https://www.jamendo.com/track/1\n",
                                                     encoding="utf-8")
    cluster = [{"query": "istanbul street"}, {"query": "istanbul aerial"}, {"query": "istanbul bosphorus"}]
    beat = {"text": " ".join(["word"] * 130), "query": "istanbul street", "cluster": cluster}
    first = dict(beat, fx=[{"type": "count", "to": 15, "at": 0.0}])
    script = {"title": "T", "why_watch": "W", "facts": [{"claim": "c", "source": "s"}],
              "segments": [{"heading": "Hook", "beats": [first] + [beat] * 9}],
              "meta": {"channel": "kinh-te-dia-danh", "plan_channel": "worth-it", "market": "en", "landmark": "Istanbul",
                       "country": "Turkey", "slug": "wi-istanbul-en", "out": "KENH/worth-it/2026-12-17_wi-istanbul"}}
    if not good:
        script["meta"].pop("plan_channel")
        script["segments"][0]["beats"][0] = beat  # hook without pop-up text
    name = "202612170622_wi-istanbul.json" if good else "bad name.json"
    (root / "06_DU_LIEU" / "kich-ban-cho" / name).write_text(json.dumps(script), encoding="utf-8")
    ep = root / "05_DAU_RA" / "KENH" / "worth-it" / "2026-12-17_wi-istanbul"
    ep.mkdir()
    for f in ("video.mp4", "thumbnail.jpg", "CREDITS.txt") if good else ("video.mp4",):
        (ep / f).write_bytes(b"x")
    if good:
        (ep / "DANG-BAI.txt").write_text("Title\n\nMusic: \"A\" by B, CC0, https://x.org/a\n", encoding="utf-8")
    ext = root / "06_DU_LIEU" / "kenh-ngoai" / "doi-tac"
    (ext / "nhan").mkdir(parents=True)
    (ext / "DANG-KY.md").write_text("trang_thai: " + ("xep-hang" if good else "cho-anh-duyet") + "\n", encoding="utf-8")
    if not good:
        (ext / "nhan" / "x.json").write_text("{}", encoding="utf-8")
        outside = dict(script, meta=dict(script["meta"], nguon="kenh-ngoai/doi-tac"))
        (root / "06_DU_LIEU" / "kich-ban-cho" / "202612170001_wi-rome.json").write_text(json.dumps(outside), encoding="utf-8")
        (root / "05_DAU_RA" / "rac").mkdir()
        (ep / "nhap.wav").write_bytes(b"x")
        (root / "06_DU_LIEU" / "kich-ban-cho" / "202612170000_wi-x.dang-dung").write_text("1")


def test_rules_checker() -> None:
    sys.path.insert(0, str(ROOT / "tools"))
    import kiem_quy_tac as K
    r = K.load_rules()
    for good in (True, False):
        tmp = Path(tempfile.mkdtemp(prefix="rules_test_"))
        try:
            _fake_tree(tmp, good)
            rep = K.run(r, tmp, check_live=False)
            errs = [m for lv, _, m in rep.items if lv == "LOI"]
            if good:
                assert not errs and not rep.count("CANH-BAO"), rep.items
            else:
                text = " ".join(errs + [m for lv, _, m in rep.items if lv == "CANH-BAO"])
                for needle in ("sai quy ước", "khóa dựng mồ côi", "không có bài nào qua kiểm bản quyền", "DANG-BAI.txt", "sai chỗ", "không dùng để đăng", "anh chưa đồng ý", "chưa được đội kịch bản soát"):
                    assert needle in text, f"checker missed: {needle}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print("OK rules checker: clean tree passes, broken tree flagged (name, lock, music licence, episode files, stray dir, outside channel)")


def test_channels_in_sync() -> None:
    import re
    import yaml
    src = (ROOT / "tools" / "day_chuyen.py").read_text(encoding="utf-8")
    block = src[src.index("CHANNELS = {"):src.index("}", src.index("CHANNELS = {"))]
    code_channels = set(re.findall(r'^\s+"([a-z-]+)": \(', block, re.M))
    rule_channels = set(yaml.safe_load((ROOT / "config" / "quy-tac.yaml").read_text(encoding="utf-8"))["channels"])
    assert code_channels == rule_channels, f"quy-tac.yaml {rule_channels ^ code_channels}"
    print(f"OK channels: {len(rule_channels)} kênh khớp giữa quy-tac.yaml và day_chuyen.py")


def main() -> None:
    test_goc_fallback()
    test_scripts_parse()
    test_launchd_template()
    test_gitignore_guards()
    test_rules_checker()
    test_channels_in_sync()


if __name__ == "__main__":
    main()
