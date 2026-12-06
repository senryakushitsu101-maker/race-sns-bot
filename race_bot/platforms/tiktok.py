"""TikTok Content Posting API（Direct Post）
注意: 監査未通過アプリの投稿は非公開（SELF_ONLY）に限定される。
      TikTok はギャンブル宣伝を禁止しているため、利用は自己責任で慎重に。"""
import os
import time

import requests

from . import PostError, check

API = "https://open.tiktokapis.com/v2"
REQUIRED = ["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"]


def _access_token() -> str:
    r = requests.post(f"{API}/oauth/token/", data={
        "client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": os.environ["TIKTOK_REFRESH_TOKEN"],
    }, timeout=30)
    d = check(r, "TikTokトークン更新")
    if "access_token" not in d:
        raise PostError(f"TikTokトークン更新失敗: {d}", 401)
    if d.get("refresh_token") and d["refresh_token"] != os.environ["TIKTOK_REFRESH_TOKEN"]:
        print("[TikTok] リフレッシュトークンが更新されました。Secret の TIKTOK_REFRESH_TOKEN を新しい値に更新してください")
    return d["access_token"]


def post(text: str, video_path: str | None = None, title: str = "", **_) -> str:
    if not video_path:
        raise PostError("動画ファイルがありません")
    token = _access_token()
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}

    info = check(requests.post(f"{API}/post/publish/creator_info/query/", headers=h, timeout=30), "TikTokクリエイター情報")["data"]
    want = os.environ.get("TIKTOK_PRIVACY", "PUBLIC_TO_EVERYONE")
    options = info.get("privacy_level_options", [])
    privacy = want if want in options else "SELF_ONLY"

    size = os.path.getsize(video_path)
    body = {
        "post_info": {
            "title": f"{title}\n{text}"[:2200], "privacy_level": privacy,
            "disable_comment": False, "disable_duet": False, "disable_stitch": False,
            # 自社サービス（予想販売）の宣伝を含むため「自分のブランド」として開示する
            "brand_organic_toggle": os.environ.get("TIKTOK_BRAND_ORGANIC", "true") == "true",
            "brand_content_toggle": False,
        },
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1},
    }
    d = check(requests.post(f"{API}/post/publish/video/init/", headers=h, json=body, timeout=30), "TikTok投稿初期化")["data"]
    with open(video_path, "rb") as f:
        r = requests.put(d["upload_url"], data=f.read(), timeout=300, headers={
            "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"})
    if r.status_code >= 400:
        raise PostError(f"TikTok動画アップロード失敗 {r.status_code}: {r.text[:300]}", r.status_code)

    pid = d["publish_id"]
    for _ in range(36):
        st = check(requests.post(f"{API}/post/publish/status/fetch/", headers=h, json={"publish_id": pid}, timeout=30), "TikTok状態確認")["data"]
        if st.get("status") == "PUBLISH_COMPLETE":
            return pid
        if st.get("status") == "FAILED":
            raise PostError(f"TikTok公開失敗: {st.get('fail_reason')}")
        time.sleep(5)
    return pid
