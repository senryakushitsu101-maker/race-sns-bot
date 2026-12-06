"""YouTube Shorts（YouTube Data API v3）
注意: 監査未通過のAPIプロジェクトからのアップロードは「非公開」に固定される"""
import os

from . import PostError

REQUIRED = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]


def post(text: str, video_path: str | None = None, title: str = "", **_) -> str:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    if not video_path:
        raise PostError("動画ファイルがありません")
    creds = Credentials(
        None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {"title": f"{title} #Shorts"[:100], "description": text[:5000], "categoryId": "17", "defaultLanguage": "ja"},
        "status": {"privacyStatus": os.environ.get("YOUTUBE_PRIVACY", "public"), "selfDeclaredMadeForKids": False},
    }
    try:
        req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(video_path, mimetype="video/mp4", resumable=True))
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        return resp["id"]
    except HttpError as e:
        raise PostError(f"YouTube投稿失敗: {e}", e.resp.status)
