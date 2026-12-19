"""Command line: python -m studio <lệnh>."""
from __future__ import annotations

import argparse

from .common import load_channels, load_env


def main() -> None:
    load_env()
    p = argparse.ArgumentParser(prog="studio", description="Địa Danh Studio")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("channels", help="Liệt kê 10 kênh")
    a = sub.add_parser("plan", help="Lên ý tưởng chủ đề cho 1 kênh hoặc tất cả")
    a.add_argument("channel", help="id kênh hoặc 'all'")
    a.add_argument("-n", type=int, default=10)
    a = sub.add_parser("add", help="Thêm chủ đề thủ công (không tốn AI)")
    a.add_argument("channel"); a.add_argument("landmark"); a.add_argument("country"); a.add_argument("angle")
    a = sub.add_parser("queue", help="Xem hàng chờ chủ đề")
    a.add_argument("channel", nargs="?", default="all")
    a = sub.add_parser("make", help="Sản xuất video (mặc định mọi thị trường của kênh)")
    a.add_argument("channel", help="id kênh hoặc 'all'")
    a.add_argument("--markets", help="ví dụ: vi,en,ja")
    a = sub.add_parser("render", help="Dựng từ kịch bản JSON có sẵn (không gọi Claude API)")
    a.add_argument("script", help="đường dẫn script.json")
    a.add_argument("--channel", required=True)
    a.add_argument("--market", default="vi")
    a.add_argument("--landmark", required=True, help="tên địa danh tiếng Anh, dùng khi tìm cảnh dự phòng")
    a.add_argument("--country", default="")
    a = sub.add_parser("contact", help="Ảnh lưới soát hình-lời từ video + tệp *_timeline.json")
    a.add_argument("video")
    a.add_argument("--out", default=None)
    a.add_argument("-n", type=int, default=24)
    args = p.parse_args()

    from . import pipeline, planner
    _, channels = load_channels()
    ids = [c["id"] for c in channels]
    if args.cmd == "channels":
        for c in channels:
            print(f"{c['id']:<18} {c['name']:<24} thị trường={c['markets']}\n   ↳ {c['question']}")
    elif args.cmd == "plan":
        for cid in (ids if args.channel == "all" else [args.channel]):
            planner.plan(cid, args.n)
    elif args.cmd == "add":
        planner.add_manual(args.channel, args.landmark, args.country, args.angle)
        print("Đã thêm.")
    elif args.cmd == "queue":
        for cid in (ids if args.channel == "all" else [args.channel]):
            q = planner.load_queue(cid)
            print(f"\n{cid}: {len(q)} chủ đề")
            for t in q:
                print(f"  - {t['landmark']} ({t['country']}): {t['angle']}")
    elif args.cmd == "render":
        print(pipeline.render_from_script(args.script, args.channel, args.market, args.landmark, args.country))
    elif args.cmd == "contact":
        from pathlib import Path
        from . import beats
        v = Path(args.video)
        out = Path(args.out) if args.out else v.with_name(v.stem + "_contact.jpg")
        print(beats.contact_sheet(v, v.with_name(v.stem + "_timeline.json"), out, args.n))
    elif args.cmd == "make":
        markets = args.markets.split(",") if args.markets else None
        if args.channel == "all":
            pipeline.make_all(markets)
        else:
            for r in pipeline.make(args.channel, markets):
                print(r)
