"""出力データの型定義（Claude の構造化出力スキーマを兼ねる）"""
from typing import Literal

from pydantic import BaseModel, Field

Sport = Literal["boat", "keirin", "keiba"]


class FocusRace(BaseModel):
    race_no: int = Field(description="レース番号")
    race_name: str = Field(description="レース名（例: 優勝戦、準決勝、メイン特別名）")
    start_time: str = Field(description="発走/締切予定 HH:MM。不明なら空文字")
    point: str = Field(description="ねらい目（40文字以内）")
    picks: list[str] = Field(description="買い目候補。買い目を出さない設定なら空配列")


class VenuePreview(BaseModel):
    venue: str = Field(description="会場名（例: 住之江、立川、中山）")
    meeting_name: str = Field(description="開催名（例: 〇〇杯、第3日目）")
    grade: str = Field(description="グレード（SG/G1/G2/G3/一般、GI/重賞/条件戦 など）")
    venue_feature: str = Field(description="会場の特徴（コース・水面・バンク・馬場の傾向。90文字以内）")
    today_trend: str = Field(description="当日の注目点・傾向（気象、開催の流れ、有力選手/馬。90文字以内）")
    focus_races: list[FocusRace] = Field(description="注目レース 2〜3個")
    x_text: str = Field(description="X用。日本語100文字以内、ハッシュタグは最大2個")
    threads_text: str = Field(description="Threads用。日本語350文字以内、改行で読みやすく、ハッシュタグは1個だけ")
    instagram_caption: str = Field(description="Instagram用。日本語500文字以内、ハッシュタグは最大5個")
    video_title: str = Field(description="縦型動画のタイトル。日本語40文字以内、ハッシュタグなし")
    video_description: str = Field(description="縦型動画の説明文。日本語200文字以内、ハッシュタグは最大3個")
    source_urls: list[str] = Field(description="データを確認した情報源URL")


class DailyPreview(BaseModel):
    date: str = Field(description="YYYY-MM-DD")
    sport: Sport
    venues: list[VenuePreview] = Field(description="会場ごとのプレビュー。確認できなければ空配列")
