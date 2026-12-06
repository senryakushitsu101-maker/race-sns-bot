import os
import time

import requests

from . import PostError, check

API = "https://graph.threads.net/v1.0"
REQUIRED = ["THREADS_ACCESS_TOKEN"]


def post(text: str, image_url: str | None = None, **_) -> str:
    token = os.environ["THREADS_ACCESS_TOKEN"]
    params = {"text": text, "access_token": token, "media_type": "IMAGE" if image_url else "TEXT"}
    if image_url:
        params["image_url"] = image_url
    cid = check(requests.post(f"{API}/me/threads", params=params, timeout=30), "Threadsコンテナ作成")["id"]
    for _ in range(24):
        st = check(requests.get(f"{API}/{cid}", params={"fields": "status,error_message", "access_token": token}, timeout=30), "Threads状態確認")
        if st.get("status") == "FINISHED":
            break
        if st.get("status") in ("ERROR", "EXPIRED"):
            raise PostError(f"Threadsメディア処理失敗: {st}")
        time.sleep(5)
    r = requests.post(f"{API}/me/threads_publish", params={"creation_id": cid, "access_token": token}, timeout=30)
    return check(r, "Threads公開")["id"]
