"""各SNSへの投稿（すべて公式APIのみ。ブラウザ自動操作や非公式ライブラリは使わない）"""


class PostError(Exception):
    """投稿エラー。halt=True のときはその日そのSNSへの投稿を停止する（連打によるBANを防ぐ）"""

    def __init__(self, msg: str, status: int | None = None):
        super().__init__(msg)
        self.status = status
        low = msg.lower()
        self.halt = status in (401, 403, 429) or any(k in low for k in ("spam", "suspend", "restrict", "limit", "duplicate", "blocked"))


def check(resp, what: str):
    if resp.status_code >= 400:
        raise PostError(f"{what} 失敗 {resp.status_code}: {resp.text[:500]}", resp.status_code)
    return resp.json() if resp.content else {}
