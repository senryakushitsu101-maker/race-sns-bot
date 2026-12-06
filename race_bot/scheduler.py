"""投稿キュー：SNSごとに投稿時刻を分散させ、1日の上限・最小間隔を守る（BAN対策）"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path


def _at(date, hhmm: str, tz) -> datetime:
    h, m = map(int, hhmm.split(":"))
    return datetime(date.year, date.month, date.day, h, m, tzinfo=tz)


def build_queue(date, tz, entries: list[dict], cfg: dict, available: set[str]) -> dict:
    """entries: [{"sport","venue","dir"}...]（会場ごと）→ SNS×会場の投稿予定を作る"""
    win = cfg["post_window"]
    start, end = _at(date, win["start"], tz), _at(date, win["end"], tz)
    now = datetime.now(tz)
    start = max(start, now)

    # 競技が偏らないよう交互に並べる
    by_sport: dict[str, list[dict]] = {}
    for e in entries:
        by_sport.setdefault(e["sport"], []).append(e)
    ordered = []
    while any(by_sport.values()):
        for s in list(by_sport):
            if by_sport[s]:
                ordered.append(by_sport[s].pop(0))

    items = []
    for name, pc in cfg["platforms"].items():
        if not pc.get("enabled"):
            continue
        targets = ordered[: pc["daily_max"]]
        if not targets:
            continue
        if name not in available:
            for e in targets:
                items.append({**e, "platform": name, "due": None, "status": "skipped", "error": "認証情報が未設定"})
            continue
        gap = max(timedelta(minutes=pc["min_interval_min"]), (end - start) / len(targets))
        t = start + timedelta(minutes=random.uniform(0, 10))  # SNSごとに開始をずらす
        for e in targets:
            due = t + timedelta(seconds=random.uniform(0, gap.total_seconds() * 0.4))
            items.append({**e, "platform": name, "due": due.isoformat(), "status": "pending"})
            t += gap
    return {"date": date.isoformat(), "halted": {}, "items": items}


def load(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def save(path: Path, q: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")


def last_posted(q: dict, platform: str) -> datetime | None:
    ts = [datetime.fromisoformat(i["posted_at"]) for i in q["items"] if i["platform"] == platform and i.get("posted_at")]
    return max(ts) if ts else None
