import os

from requests_oauthlib import OAuth1Session

from . import check

API = "https://api.x.com/2"
REQUIRED = ["X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET"]


def post(text: str, image_path: str | None = None, **_) -> str:
    s = OAuth1Session(*(os.environ[k] for k in REQUIRED))
    payload: dict = {"text": text}
    if image_path:
        with open(image_path, "rb") as f:
            r = s.post(f"{API}/media/upload", files={"media": f}, data={"media_category": "tweet_image"}, timeout=60)
        payload["media"] = {"media_ids": [check(r, "X画像アップロード")["data"]["id"]]}
    r = s.post(f"{API}/tweets", json=payload, timeout=30)
    return check(r, "X投稿")["data"]["id"]
