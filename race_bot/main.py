"""
使い方:
  python -m race_bot.main generate            # [APIキー方式] 調査→文章→画像/動画→投稿キュー作成
  python -m race_bot.main build               # [定期タスク方式] state/日付/競技/draft.json から画像/動画→投稿キュー作成
  python -m race_bot.main check FILE...       # draft.json の形式・表現チェック
  python -m race_bot.main post                # 時刻が来た投稿を実行（1回の実行でSNSごとに最大1件）
  python -m race_bot.main status              # 本日の投稿予定・結果を表示
  python -m race_bot.main demo                # サンプルデータで画像/動画/キューを作る（APIキー不要）
環境変数 DRY_RUN=true の間は実際には投稿しない
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import scheduler
from .compliance import ComplianceError, check_and_format
from .media import render_all
from .models import DailyPreview
from .platforms import PostError

JST = timezone(timedelta(hours=9))
ROOT = Path(os.environ.get("BOT_ROOT", "."))
STATE = ROOT / "state"
MEDIA = ROOT / "media"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PLATFORMS = ["x", "threads", "instagram", "youtube", "tiktok"]


def today():
    return datetime.now(JST).date()


def dry_run() -> bool:
    return os.environ.get("DRY_RUN", "true").lower() != "false"


def available_platforms() -> set[str]:
    ok = set()
    for name in PLATFORMS:
        mod = importlib.import_module(f".platforms.{name}", __package__)
        if all(os.environ.get(k) for k in mod.REQUIRED):
            ok.add(name)
    return ok


def process(preview: DailyPreview, date, notes: str | None = None) -> list[dict]:
    """チェック→メディア生成→保存。キュー用の会場エントリを返す"""
    ymd = date.strftime("%Y%m%d")
    sdir = STATE / ymd / preview.sport
    sdir.mkdir(parents=True, exist_ok=True)
    if notes:
        (sdir / "notes.md").write_text(notes, encoding="utf-8")

    need_video = any(CONFIG["platforms"][p].get("enabled") for p in ("youtube", "tiktok"))
    kept, entries = [], []
    for v in preview.venues:
        try:
            v = check_and_format(v, preview.sport, CONFIG["include_picks"])
        except ComplianceError as e:
            print(f"  [除外] {v.venue}: {e}", file=sys.stderr)
            continue
        kept.append(v)
        mdir = MEDIA / ymd / preview.sport / f"{len(kept)}"
        files = render_all(preview, v, mdir, CONFIG["cta_text"], need_video)
        entries.append({"sport": preview.sport, "venue": v.venue, "index": len(kept) - 1,
                        "media": {k: str(Path(f).relative_to(MEDIA)) for k, f in files.items()}})
        print(f"  {v.venue}: {', '.join(files)}")
    preview.venues = kept
    (sdir / "preview.json").write_text(preview.model_dump_json(indent=2), encoding="utf-8")
    return entries


def guard_existing(date, overwrite: bool):
    """同じ日に作り直すと二重投稿になるため、既存キューがあれば止める"""
    qpath = STATE / date.strftime("%Y%m%d") / "queue.json"
    if qpath.exists() and not overwrite:
        sys.exit(f"本日のキューは作成済みです（{qpath}）。作り直す場合は --overwrite（投稿済みも再投稿されます）")


def make_queue(date, entries):
    q = scheduler.build_queue(date, JST, entries, CONFIG, available_platforms())
    scheduler.save(STATE / date.strftime("%Y%m%d") / "queue.json", q)
    return q


def cmd_generate(args):
    from .research import build_preview

    date = today()
    guard_existing(date, args.overwrite)
    entries = []
    for sport, sc in CONFIG["sports"].items():
        if not sc.get("enabled") or (args.sport != "all" and args.sport != sport):
            continue
        print(f"== {sport}: 調査中 ...")
        try:
            preview, notes = build_preview(sport, date, sc, CONFIG["include_picks"], CONFIG["cta_text"])
        except Exception as e:
            print(f"  [エラー] {sport}: {e}", file=sys.stderr)
            continue
        entries += process(preview, date, notes)
    finish(date, entries)


def finish(date, entries):
    if not entries:
        print("投稿できる会場がありませんでした（キューは作成しません）")
        return
    q = make_queue(date, entries)
    print(f"投稿予定 {sum(i['status'] == 'pending' for i in q['items'])} 件")


def load_draft(path: Path) -> DailyPreview:
    return DailyPreview.model_validate_json(path.read_text(encoding="utf-8"))


def cmd_build(args):
    """Claude（定期タスク）が保存した state/日付/競技/draft.json から画像・投稿予定を作る"""
    date = today()
    day = STATE / date.strftime("%Y%m%d")
    drafts = sorted(day.glob("*/draft.json"))
    if not drafts:
        print(f"{day} に draft.json がありません")
        return
    guard_existing(date, args.overwrite)
    entries = []
    for d in drafts:
        preview = load_draft(d)
        if not CONFIG["sports"].get(preview.sport, {}).get("enabled"):
            continue
        print(f"== {preview.sport}")
        notes = d.with_name("notes.md")
        entries += process(preview, date, notes.read_text(encoding="utf-8") if notes.exists() else None)
    finish(date, entries)


def cmd_check(args):
    """draft.json の形式と表現をチェック（定期タスクが保存前に使う）"""
    ok = True
    for path in args.paths:
        try:
            p = load_draft(Path(path))
        except Exception as e:
            print(f"NG {path}: 形式エラー {e}")
            ok = False
            continue
        for v in p.venues:
            try:
                check_and_format(v.model_copy(deep=True), p.sport, CONFIG["include_picks"])
                print(f"OK {path}: {v.venue}")
            except ComplianceError as e:
                print(f"NG {path}: {v.venue}: {e}")
                ok = False
    sys.exit(0 if ok else 1)


def _content(item, v):
    p = item["platform"]
    media = item["media"]
    base = os.environ.get("PUBLIC_MEDIA_BASE_URL", "").rstrip("/")
    url = lambda k: f"{base}/{media[k]}" if base and k in media else None
    path = lambda k: str(MEDIA / media[k]) if k in media and (MEDIA / media[k]).exists() else None
    if p == "x":
        return dict(text=v.x_text, image_path=path("landscape"))
    if p == "threads":
        return dict(text=v.threads_text, image_url=url("portrait"))
    if p == "instagram":
        return dict(text=v.instagram_caption, image_url=url("portrait"))
    return dict(text=v.video_description, title=v.video_title, video_path=path("short"))


def cmd_post(args):
    date = today()
    qpath = STATE / date.strftime("%Y%m%d") / "queue.json"
    q = scheduler.load(qpath)
    if not q:
        print("本日の投稿キューがありません（先に generate を実行）")
        return
    now = datetime.now(JST)
    previews = {}
    for platform in PLATFORMS:
        if platform in q["halted"]:
            continue
        pending = [i for i in q["items"] if i["platform"] == platform and i["status"] == "pending"]
        due = [i for i in pending if args.force or datetime.fromisoformat(i["due"]) <= now]
        if not due:
            continue
        last = scheduler.last_posted(q, platform)
        gap = timedelta(minutes=CONFIG["platforms"][platform]["min_interval_min"])
        if last and now - last < gap and not args.force:
            continue
        item = due[0]  # 1回の実行で1SNSにつき1件だけ
        key = (date, item["sport"])
        if key not in previews:
            previews[key] = DailyPreview.model_validate_json(
                (STATE / date.strftime("%Y%m%d") / item["sport"] / "preview.json").read_text(encoding="utf-8"))
        v = previews[key].venues[item["index"]]
        content = _content(item, v)

        if dry_run():
            print(f"--- [DRY RUN] {platform} / {item['sport']} / {item['venue']}")
            print(json.dumps(content, ensure_ascii=False, indent=2))
            continue
        mod = importlib.import_module(f".platforms.{platform}", __package__)
        try:
            item["post_id"] = mod.post(**content)
            item["status"], item["posted_at"] = "posted", datetime.now(JST).isoformat()
            print(f"[投稿] {platform} {item['venue']}: {item['post_id']}")
        except PostError as e:
            item["status"], item["error"] = "failed", str(e)
            print(f"[失敗] {platform} {item['venue']}: {e}", file=sys.stderr)
            if e.halt:
                q["halted"][platform] = str(e)
                print(f"[停止] {platform} は本日の投稿を停止しました", file=sys.stderr)
        except Exception as e:
            item["status"], item["error"] = "failed", repr(e)
            print(f"[失敗] {platform} {item['venue']}: {e!r}", file=sys.stderr)
        scheduler.save(qpath, q)


def cmd_post_one(args):
    """テスト用：指定した1件だけを今すぐ投稿する（DRY_RUN を無視）"""
    date = today()
    ymd = date.strftime("%Y%m%d")
    qpath = STATE / ymd / "queue.json"
    q = scheduler.load(qpath) or {"date": date.isoformat(), "halted": {}, "items": []}
    item = next((i for i in q["items"] if i["platform"] == args.platform and i["sport"] == args.sport
                 and i["index"] == args.index), None)
    if item and item["status"] == "posted":
        sys.exit(f"既に投稿済みです: {item.get('post_id')}")
    preview = DailyPreview.model_validate_json((STATE / ymd / args.sport / "preview.json").read_text(encoding="utf-8"))
    v = preview.venues[args.index]
    if item is None:
        base = f"{ymd}/{args.sport}/{args.index + 1}"
        item = {"sport": args.sport, "venue": v.venue, "index": args.index, "platform": args.platform, "due": None,
                "media": {"landscape": f"{base}/landscape.png", "portrait": f"{base}/portrait.jpg", "short": f"{base}/short.mp4"}}
        q["items"].append(item)
    content = _content(item, v)
    if args.no_image:
        content.pop("image_path", None)
        content.pop("image_url", None)
    print(f"[テスト投稿] {args.platform} / {v.venue}")
    print(content["text"])
    mod = importlib.import_module(f".platforms.{args.platform}", __package__)
    try:
        item["post_id"] = mod.post(**content)
        item["status"], item["posted_at"], item["error"] = "posted", datetime.now(JST).isoformat(), ""
        print(f"成功: {item['post_id']}")
    except PostError as e:
        item["status"], item["error"] = "failed", str(e)
        print(f"失敗: {e}", file=sys.stderr)
    scheduler.save(qpath, q)
    sys.exit(0 if item["status"] == "posted" else 1)


def cmd_status(args):
    q = scheduler.load(STATE / today().strftime("%Y%m%d") / "queue.json")
    if not q:
        print("本日のキューなし")
        return
    for i in sorted(q["items"], key=lambda i: (i["platform"], i["due"] or "")):
        due = i["due"][11:16] if i["due"] else "--:--"
        print(f"{i['platform']:10} {due}  {i['sport']:6} {i['venue']:6} {i['status']:8} {i.get('error', '')[:60]}")
    for p, why in q["halted"].items():
        print(f"[停止中] {p}: {why[:100]}")


def cmd_demo(args):
    date = today()
    guard_existing(date, args.overwrite)
    data = json.loads((ROOT / "samples" / "demo.json").read_text(encoding="utf-8"))
    entries = []
    for d in data:
        d["date"] = date.isoformat()
        entries += process(DailyPreview.model_validate(d), date)
    q = make_queue(date, entries)
    print(f"投稿予定 {sum(i['status'] == 'pending' for i in q['items'])} 件 / スキップ {sum(i['status'] == 'skipped' for i in q['items'])} 件")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--sport", choices=["boat", "keirin", "keiba", "all"], default="all")
    g.add_argument("--overwrite", action="store_true")
    pp = sub.add_parser("post")
    pp.add_argument("--force", action="store_true", help="予定時刻・間隔を無視（テスト用）")
    b = sub.add_parser("build")
    b.add_argument("--overwrite", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("paths", nargs="+")
    po = sub.add_parser("post-one")
    po.add_argument("--platform", required=True, choices=PLATFORMS)
    po.add_argument("--sport", required=True)
    po.add_argument("--index", type=int, default=0)
    po.add_argument("--no-image", action="store_true")
    sub.add_parser("status")
    dm = sub.add_parser("demo")
    dm.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    {"generate": cmd_generate, "build": cmd_build, "check": cmd_check, "post": cmd_post, "post-one": cmd_post_one, "status": cmd_status, "demo": cmd_demo}[args.cmd](args)


if __name__ == "__main__":
    main()
