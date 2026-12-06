"""BAN・炎上・景品表示法対策：投稿前の表現チェックと各SNSの形式調整"""
from __future__ import annotations

import re

from .models import VenuePreview

# 的中・利益を保証/示唆する表現（景品表示法の誇大表示、各SNSのスパム/詐欺判定の対象になりやすい）
NG_PATTERNS = [
    r"必勝", r"必ず(当|勝|儲)", r"絶対", r"確実", r"100\s*[%％]", r"鉄板", r"保証",
    r"稼げ", r"稼ぐ", r"儲か", r"儲け", r"爆益", r"爆勝", r"回収率\s*\d", r"的中率\s*\d",
    r"損(は|を)?しない", r"元本", r"不労所得", r"副業", r"投資", r"資産", r"借金", r"一攫千金",
    r"LINE(登録|追加)", r"DM(ください|下さい|で)", r"今すぐ",
]
NG_RE = re.compile("|".join(NG_PATTERNS))
URL_RE = re.compile(r"https?://\S+")

TICKET = {"boat": "舟券", "keirin": "車券", "keiba": "馬券"}

# SNSごとのハッシュタグ上限
TAG_LIMIT = {"x": 2, "threads": 1, "instagram": 5, "video": 3}


class ComplianceError(Exception):
    pass


def disclaimer(sport: str, short: bool = False) -> str:
    if short:
        return "※20歳未満は購入不可"
    return f"※{TICKET[sport]}の購入は20歳から。予想は参考情報であり的中を保証するものではありません。"


def find_ng(text: str) -> list[str]:
    return sorted({m.group(0) for m in NG_RE.finditer(text)})


def limit_hashtags(text: str, n: int) -> str:
    seen = 0

    def repl(m):
        nonlocal seen
        seen += 1
        return m.group(0) if seen <= n else ""

    text = re.sub(r"[#＃][^\s#＃]+", repl, text)
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"[ \t]{2,}", " ", text)).strip()


def x_weighted_len(text: str) -> int:
    """X の文字数カウント（日本語などは2、URLは23）"""
    n = 0
    for part in re.split(r"(https?://\S+)", text):
        if part.startswith("http"):
            n += 23
            continue
        for ch in part:
            c = ord(ch)
            n += 1 if (c <= 0x10FF or 0x2000 <= c <= 0x200D or 0x2010 <= c <= 0x201F or 0x2032 <= c <= 0x2037) else 2
    return n


def fit_x(text: str, limit: int = 280) -> str:
    if x_weighted_len(text) <= limit:
        return text
    lines = text.split("\n")
    tail = "\n".join(l for l in lines if l.startswith(("#", "※")))
    body = "\n".join(l for l in lines if not l.startswith(("#", "※")))
    while body and x_weighted_len(body + "…\n" + tail) > limit:
        body = body[:-1]
    return (body + "…\n" + tail).strip()


def check_and_format(v: VenuePreview, sport: str, include_picks: bool) -> VenuePreview:
    """NG表現があれば ComplianceError。問題なければ各SNS向けに整形して返す"""
    fields = ["venue_feature", "today_trend", "x_text", "threads_text",
              "instagram_caption", "video_title", "video_description"]
    texts = [getattr(v, f) for f in fields] + [r.point for r in v.focus_races]
    ng = find_ng("\n".join(texts))
    if ng:
        raise ComplianceError(f"NG表現: {', '.join(ng)}")
    if not v.source_urls:
        raise ComplianceError("情報源URLがありません")
    if not v.focus_races or any(not (1 <= r.race_no <= 12) for r in v.focus_races):
        raise ComplianceError("注目レースのR番号が不正です")
    if not include_picks:
        for r in v.focus_races:
            r.picks = []

    for f in fields:
        setattr(v, f, URL_RE.sub("", getattr(v, f)).strip())

    v.x_text = fit_x(limit_hashtags(v.x_text, TAG_LIMIT["x"]) + "\n" + disclaimer(sport, short=True))
    v.threads_text = (limit_hashtags(v.threads_text, TAG_LIMIT["threads"]) + "\n\n" + disclaimer(sport))[:500]
    v.instagram_caption = (limit_hashtags(v.instagram_caption, TAG_LIMIT["instagram"]) + "\n\n" + disclaimer(sport))[:2200]
    v.video_title = re.sub(r"[#＃]\S+", "", v.video_title).strip()[:60]
    v.video_description = (limit_hashtags(v.video_description, TAG_LIMIT["video"]) + "\n\n" + disclaimer(sport))[:1000]
    return v
