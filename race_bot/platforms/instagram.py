"""Instagram API with Instagram Login（プロアカウント=ビジネス/クリエイター が必要）"""
import os
import time

import requests

from . import PostError, check

REQUIRED = ["INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID"]


def _base():
    host = os.environ.get("INSTAGRAM_GRAPH_HOST", "graph.instagram.com")
    ver = os.environ.get("INSTAGRAM_API_VERSION", "v23.0")
    return f"https://{host}/{ver}/{os.environ['INSTAGRAM_USER_ID']}", os.environ["INSTAGRAM_ACCESS_TOKEN"]


def quota_left() -> int | None:
    base, token = _base()
    try:
        r = requests.get(f"{base}/content_publishing_limit", params={"fields": "quota_usage,config", "access_token": token}, timeout=30)
        d = r.json()["data"][0]
        return d["config"]["quota_total"] - d["quota_usage"]
    except Exception:
        return None


def post(text: str, image_url: str | None = None, **_) -> str:
    if not image_url:
        raise PostError("Instagram は画像の公開URLが必要です（PUBLIC_MEDIA_BASE_URL を設定）")
    left = quota_left()
    if left is not None and left <= 5:
        raise PostError(f"Instagram 投稿枠の残りが少ないため停止（残り{left}）", 429)
    base, token = _base()
    cid = check(requests.post(f"{base}/media", params={"image_url": image_url, "caption": text, "access_token": token}, timeout=60), "Instagramコンテナ作成")["id"]
    host = base.rsplit("/", 1)[0]
    for _ in range(24):
        st = check(requests.get(f"{host}/{cid}", params={"fields": "status_code", "access_token": token}, timeout=30), "Instagram状態確認")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise PostError(f"Instagramメディア処理失敗: {st}")
        time.sleep(5)
    return check(requests.post(f"{base}/media_publish", params={"creation_id": cid, "access_token": token}, timeout=60), "Instagram公開")["id"]
