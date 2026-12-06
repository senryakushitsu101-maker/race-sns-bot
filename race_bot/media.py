"""SNS別メディア生成
- landscape.png : 1200x675  (X)
- portrait.jpg  : 1080x1350 (Instagram / Threads)
- short.mp4     : 1080x1920 縦型スライド動画 (TikTok / YouTube Shorts)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .compliance import TICKET
from .models import DailyPreview, VenuePreview

FONT_CANDIDATES = [
    os.environ.get("FONT_PATH", ""),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
    "C:/Windows/Fonts/meiryob.ttc",
]

THEME = {
    "boat":   {"label": "BOAT RACE", "accent": (0, 170, 230), "bg": (10, 28, 52), "panel": (20, 46, 80)},
    "keirin": {"label": "KEIRIN", "accent": (235, 70, 50), "bg": (36, 16, 20), "panel": (64, 28, 34)},
    "keiba":  {"label": "KEIBA", "accent": (40, 160, 90), "bg": (14, 34, 24), "panel": (26, 60, 42)},
}
WHITE, SUB, GOLD = (255, 255, 255), (200, 210, 225), (255, 225, 120)


def _font_path() -> str:
    for p in FONT_CANDIDATES:
        if p and Path(p).exists():
            return p
    raise FileNotFoundError("日本語フォントが見つかりません。FONT_PATH を設定してください")


_cache: dict[int, ImageFont.FreeTypeFont] = {}


def F(size: int) -> ImageFont.FreeTypeFont:
    if size not in _cache:
        _cache[size] = ImageFont.truetype(_font_path(), size)
    return _cache[size]


def wrap(d: ImageDraw.ImageDraw, text: str, font, max_w: int, max_lines: int) -> list[str]:
    lines, cur = [], ""
    for ch in text.replace("\n", ""):
        if d.textlength(cur + ch, font=font) > max_w:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:-1] + "…"
    return lines


def label(d, x, y, text, size, accent) -> int:
    f = F(size)
    w = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + w + size, y + size * 1.5], radius=size // 3, fill=accent)
    d.text((x + size / 2, y + size * 0.2), text, font=f, fill=WHITE)
    return int(y + size * 1.5 + size * 0.5)


def paragraph(d, x, y, text, size, width, max_lines, color=WHITE, gap=1.45) -> int:
    for line in wrap(d, text, F(size), width, max_lines):
        d.text((x, y), line, font=F(size), fill=color)
        y += int(size * gap)
    return y


def race_lines(v: VenuePreview) -> list[tuple[str, str, str]]:
    out = []
    for r in v.focus_races[:3]:
        head = f"{r.race_no}R {r.race_name}" + (f"  {r.start_time}" if r.start_time else "")
        out.append((head, r.point, "  ".join(r.picks[:4])))
    return out


def header(d, W, h, sport, v, date, title_size, meta_size):
    t = THEME[sport]
    d.rectangle([0, 0, W, h], fill=t["accent"])
    d.text((int(W * 0.03), int(h * 0.12)), f"{t['label']}  会場別プレビュー", font=F(meta_size), fill=WHITE)
    d.text((int(W * 0.03), int(h * 0.40)), v.venue, font=F(title_size), fill=WHITE)
    meta = f"{date.replace('-', '/')}  {v.grade}"
    d.text((W - int(W * 0.03) - d.textlength(meta, font=F(meta_size)), int(h * 0.12)), meta, font=F(meta_size), fill=WHITE)
    mt = wrap(d, v.meeting_name, F(meta_size), int(W * 0.62), 1)
    if mt:
        d.text((W - int(W * 0.03) - d.textlength(mt[0], font=F(meta_size)), int(h * 0.62)), mt[0], font=F(meta_size), fill=WHITE)


def footer(d, W, H, sport, size):
    text = f"※{TICKET[sport]}の購入は20歳から。予想は参考情報であり的中を保証するものではありません。"
    for i, line in enumerate(wrap(d, text, F(size), W - 48, 2)):
        d.text((24, H - 24 - size * 1.4 * (2 - i)), line, font=F(size), fill=(170, 180, 195))


# ---------- X 用 横長 ----------
def render_landscape(p: DailyPreview, v: VenuePreview, out: Path) -> Path:
    W, H = 1200, 675
    t = THEME[p.sport]
    img = Image.new("RGB", (W, H), t["bg"])
    d = ImageDraw.Draw(img)
    header(d, W, 110, p.sport, v, p.date, 46, 22)

    lx, lw = 32, 540
    y = 132
    y = label(d, lx, y, "会場の特徴", 22, t["accent"])
    y = paragraph(d, lx, y, v.venue_feature, 21, lw, 4) + 12
    y = label(d, lx, y, "本日の注目点", 22, t["accent"])
    paragraph(d, lx, y, v.today_trend, 21, lw, 4)

    px, pw = 600, W - 600 - 24
    d.rounded_rectangle([px, 130, px + pw, H - 60], radius=16, fill=t["panel"])
    y = label(d, px + 18, 146, "注目レース・ねらい目", 22, t["accent"])
    for head, point, picks in race_lines(v):
        d.text((px + 20, y), head, font=F(24), fill=GOLD)
        y += 34
        y = paragraph(d, px + 20, y, point, 19, pw - 40, 2, color=SUB)
        if picks:
            d.text((px + 20, y), "買い目 " + picks, font=F(19), fill=WHITE)
            y += 28
        y += 10
    footer(d, W, H, p.sport, 15)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    return out


# ---------- Instagram / Threads 用 縦長 ----------
def render_portrait(p: DailyPreview, v: VenuePreview, out: Path) -> Path:
    W, H = 1080, 1350
    t = THEME[p.sport]
    img = Image.new("RGB", (W, H), t["bg"])
    d = ImageDraw.Draw(img)
    header(d, W, 200, p.sport, v, p.date, 76, 30)

    x, w = 48, W - 96
    y = 236
    y = label(d, x, y, "会場の特徴", 32, t["accent"])
    y = paragraph(d, x, y, v.venue_feature, 32, w, 4) + 16
    y = label(d, x, y, "本日の注目点", 32, t["accent"])
    y = paragraph(d, x, y, v.today_trend, 32, w, 4) + 20

    d.rounded_rectangle([x - 16, y, W - 32, H - 110], radius=20, fill=t["panel"])
    y = label(d, x, y + 20, "注目レース・ねらい目", 32, t["accent"])
    for head, point, picks in race_lines(v):
        if y > H - 220:
            break
        d.text((x, y), head, font=F(36), fill=GOLD)
        y += 50
        y = paragraph(d, x, y, point, 28, w - 16, 2, color=SUB)
        if picks:
            d.text((x, y), "買い目 " + picks, font=F(28), fill=WHITE)
            y += 40
        y += 14
    footer(d, W, H, p.sport, 22)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=90)  # Instagram は JPEG のみ
    return out


# ---------- TikTok / YouTube Shorts 用 縦型動画 ----------
def _slide(p: DailyPreview, title: str, body: list[tuple[str, str]], big: str | None = None) -> Image.Image:
    W, H = 1080, 1920
    t = THEME[p.sport]
    img = Image.new("RGB", (W, H), t["bg"])
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 260], fill=t["accent"])
    d.text((60, 70), f"{t['label']}  会場別プレビュー", font=F(40), fill=WHITE)
    d.text((60, 140), p.date.replace("-", "/"), font=F(44), fill=WHITE)

    # 本文は別レイヤーに描いて、縦中央に配置する
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    y = 0
    if big:
        for line in wrap(ld, big, F(130), W - 120, 2):
            ld.text((60, y), line, font=F(130), fill=WHITE)
            y += 160
        y += 30
    y = label(ld, 60, y, title, 56, t["accent"]) + 16
    for head, text in body:
        if head:
            ld.text((60, y), head, font=F(58), fill=GOLD)
            y += 82
        y = paragraph(ld, 60, y, text, 54, W - 120, 7, gap=1.5) + 40
    top = 260 + max(40, (H - 260 - 160 - y) // 2)
    img.paste(layer, (0, top), layer)
    footer(d, W, H, p.sport, 30)
    return img


def render_short(p: DailyPreview, v: VenuePreview, out: Path, cta: str, sec_per_slide: float = 3.5) -> Path | None:
    if not shutil.which("ffmpeg"):
        print("[warn] ffmpeg がないため動画を作れません")
        return None
    slides = [
        _slide(p, v.grade or "本日の開催", [("", v.meeting_name)], big=v.venue),
        _slide(p, "会場の特徴", [("", v.venue_feature)]),
        _slide(p, "本日の注目点", [("", v.today_trend)]),
        _slide(p, "注目レース・ねらい目", [(h, pt + (f"\n買い目 {pk}" if pk else "")) for h, pt, pk in race_lines(v)]),
        _slide(p, "フォローで毎日更新", [("", cta)], big=v.venue),
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    fade = 0.5
    with tempfile.TemporaryDirectory() as tmp:
        inputs, paths = [], []
        for i, s in enumerate(slides):
            fp = Path(tmp) / f"s{i}.png"
            s.save(fp)
            inputs += ["-loop", "1", "-t", str(sec_per_slide), "-i", str(fp)]
        # クロスフェードでつなぐ
        chain, last = [], "0:v"
        for i in range(1, len(slides)):
            offset = i * (sec_per_slide - fade)
            tag = f"v{i}"
            chain.append(f"[{last}][{i}:v]xfade=transition=fade:duration={fade}:offset={offset:.2f}[{tag}]")
            last = tag
        total = len(slides) * (sec_per_slide - fade) + fade
        cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs,
               "-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=44100:cl=stereo",
               "-filter_complex", ";".join(chain) + f";[{last}]format=yuv420p[out]",
               "-map", "[out]", "-map", f"{len(slides)}:a",
               "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "23",
               "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True)
    return out


def render_all(p: DailyPreview, v: VenuePreview, d: Path, cta: str, video: bool) -> dict[str, str]:
    files = {
        "landscape": render_landscape(p, v, d / "landscape.png"),
        "portrait": render_portrait(p, v, d / "portrait.jpg"),
    }
    if video:
        mp4 = render_short(p, v, d / "short.mp4", cta)
        if mp4:
            files["short"] = mp4
    return {k: str(f) for k, f in files.items()}
