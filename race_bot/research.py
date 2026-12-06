"""Claude（Web検索・Webフェッチ）で当日の開催を調べ、会場別プレビューを作る"""
from __future__ import annotations

import os

import anthropic

from .models import DailyPreview

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
BETAS = ["server-side-fallback-2026-07-01"]
WEEKDAYS = "月火水木金土日"

SPORT_JA = {"boat": "競艇（ボートレース）", "keirin": "競輪", "keiba": "競馬（JRA・地方競馬）"}

SOURCES = {
    "boat": (
        "- 本日の開催一覧: https://www.boatrace.jp/owpc/pc/race/index?hd={ymd}\n"
        "- 出走表: https://www.boatrace.jp/owpc/pc/race/racelist?rno=<R番号>&jcd=<場コード2桁>&hd={ymd}\n"
        "- 直前情報・水面気象: https://www.boatrace.jp/owpc/pc/race/beforeinfo?rno=<R番号>&jcd=<場コード2桁>&hd={ymd}"
    ),
    "keirin": (
        "- KEIRIN.JP: https://keirin.jp/pc/top\n"
        "- Web検索「{date_ja} 競輪 開催」「{date_ja} 競輪 出走表」で公式・大手情報サイトの出走表を開く"
    ),
    "keiba": (
        "- JRA: https://www.jra.go.jp/\n"
        "- 地方競馬（NAR）: https://www.keiba.go.jp/\n"
        "- Web検索「{date_ja} 競馬 出馬表」で当日の開催場と出馬表を開く"
    ),
}

RESEARCH_PROMPT = """あなたは公営競技の予想記事を書くプロの記者です。
{date_ja}（{weekday}）に開催される{sport_ja}について、会場別のSNS向けプレビューを作るための調査をしてください。

## 対象会場
{venue_rule}

## 手順
1. 下記の情報源とWeb検索で、本日の開催場・開催名・グレードを確認する
{sources}
2. 各対象会場について、会場の特徴（コース形状・水面/バンク/馬場の傾向・有利な枠/コース/脚質）と、当日の注目点（気象、開催日程、有力選手/有力馬）をまとめる
3. 各会場の注目レースを2〜3個選び、出走表を実際に開いて確認し、ねらい目をまとめる{picks_rule}

## 厳守事項
- 出走表・公式ページで確認できた情報だけを使う。選手名・馬名・数値を推測や記憶で埋めない
- 本日開催がない会場は含めない。何も確認できなければ「確認できなかった」と書く
- 「絶対」「必勝」「確実」「稼げる」など、的中や利益を保証・示唆する表現は使わない
- 確認したページのURLを会場ごとに記録する

最後に、会場ごとに 開催名 / グレード / 会場の特徴 / 当日の注目点 / 注目レース（R番号・レース名・時刻・ねらい目{picks_label}）/ 情報源URL を書き出してください。"""

STRUCTURE_PROMPT = """以下は{date}の{sport_ja}の調査メモです。会場ごとにSNS投稿用データへ変換してください。

## ルール
- メモにない選手名・馬名・数値を作らない。確認できなかった会場は venues に入れない
- 投稿文は各SNSで**言い回し・構成を変える**（同じ文章の使い回しは禁止。スパム判定を避けるため）
  - x_text: 短く要点だけ。会場名を冒頭に【】で。ハッシュタグは {tag1} を含め最大2個
  - threads_text: 会話調で、特徴→注目点→ねらい目の順。ハッシュタグは {tag1} の1個だけ
  - instagram_caption: 見出し＋箇条書き。最後に「{cta}」。ハッシュタグは最大5個
  - video_title / video_description: 動画を見たくなる一言タイトルと、要点の説明。説明のハッシュタグは最大3個
- URLは本文に入れない
- {picks_rule}
- 「絶対」「必勝」「確実」「鉄板」「稼げる」「儲かる」「回収率〇%」など、的中や利益を保証・示唆する表現は禁止
- 20歳未満の注意書きはプログラムで付けるので不要

## 調査メモ
{notes}"""

MAIN_TAG = {"boat": "#ボートレース", "keirin": "#競輪", "keiba": "#競馬"}


def _venue_rule(cfg: dict) -> str:
    venues, n = cfg.get("venues", "auto"), cfg.get("max_venues", 2)
    if venues == "auto":
        return (f"本日開催している会場から最大{n}会場を選ぶ。グレードが高い開催（SG/G1/GI/重賞）、"
                "優勝戦・決勝・最終日など見どころの多い会場を優先する。")
    return f"次の会場のうち、本日開催しているもの（最大{n}会場）: {'、'.join(venues)}"


def research(sport: str, date, cfg: dict, include_picks: bool) -> str:
    client = anthropic.Anthropic()
    ymd = date.strftime("%Y%m%d")
    date_ja = f"{date.year}年{date.month}月{date.day}日"
    prompt = RESEARCH_PROMPT.format(
        date_ja=date_ja, weekday=WEEKDAYS[date.weekday()], sport_ja=SPORT_JA[sport],
        venue_rule=_venue_rule(cfg), sources=SOURCES[sport].format(ymd=ymd, date_ja=date_ja),
        picks_rule="。買い目候補（2〜4点）も挙げる" if include_picks else "。買い目は出さない（ねらい目の考え方まで）",
        picks_label="・買い目" if include_picks else "",
    )
    tools = [
        {"type": "web_search_20260318", "name": "web_search", "max_uses": 10,
         "user_location": {"type": "approximate", "country": "JP", "timezone": "Asia/Tokyo"}},
        {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 20},
    ]
    messages = [{"role": "user", "content": prompt}]
    for _ in range(5):  # pause_turn の継続
        with client.beta.messages.stream(
            model=MODEL, max_tokens=64000, betas=BETAS, fallbacks="default",
            thinking={"type": "adaptive"}, output_config={"effort": "high"},
            tools=tools, messages=messages,
        ) as stream:
            resp = stream.get_final_message()
        if resp.stop_reason == "refusal":
            raise RuntimeError(f"Claude が応答を拒否しました: {resp.stop_details}")
        if resp.stop_reason == "pause_turn":
            messages = [messages[0], {"role": "assistant", "content": resp.content}]
            continue
        break
    notes = "\n".join(b.text for b in resp.content if b.type == "text").strip()
    if not notes:
        raise RuntimeError("調査メモが空でした")
    return notes


def structure(sport: str, date, notes: str, include_picks: bool, cta: str) -> DailyPreview:
    client = anthropic.Anthropic()
    resp = client.beta.messages.parse(
        model=MODEL, max_tokens=16000, betas=BETAS, fallbacks="default",
        output_config={"effort": "medium"}, output_format=DailyPreview,
        messages=[{"role": "user", "content": STRUCTURE_PROMPT.format(
            date=date.isoformat(), sport_ja=SPORT_JA[sport], tag1=MAIN_TAG[sport], cta=cta,
            picks_rule="picks には買い目候補を入れてよい" if include_picks else "picks は必ず空配列。本文にも具体的な買い目は書かない",
            notes=notes,
        )}],
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"構造化に失敗しました（stop_reason={resp.stop_reason}）")
    p = resp.parsed_output
    p.date, p.sport = date.isoformat(), sport
    return p


def build_preview(sport: str, date, cfg: dict, include_picks: bool, cta: str) -> tuple[DailyPreview, str]:
    notes = research(sport, date, cfg, include_picks)
    return structure(sport, date, notes, include_picks, cta), notes
