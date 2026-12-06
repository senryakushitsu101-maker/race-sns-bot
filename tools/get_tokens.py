"""各SNSのトークン取得ヘルパー（自分のパソコンで実行する）

  python tools/get_tokens.py youtube   CLIENT_SECRET_JSONのパス
  python tools/get_tokens.py tiktok    CLIENT_KEY CLIENT_SECRET REDIRECT_URI
  python tools/get_tokens.py threads   APP_SECRET 短期トークン
  python tools/get_tokens.py instagram APP_SECRET 短期トークン

表示された値を GitHub の Secrets に登録してください。値は他人に見せないこと。
"""
import secrets
import sys
import urllib.parse

import requests


def youtube(client_json):
    # pip install google-auth-oauthlib
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(client_json, ["https://www.googleapis.com/auth/youtube.upload"])
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    print("\nYOUTUBE_CLIENT_ID     =", creds.client_id)
    print("YOUTUBE_CLIENT_SECRET =", creds.client_secret)
    print("YOUTUBE_REFRESH_TOKEN =", creds.refresh_token)


def tiktok(client_key, client_secret, redirect_uri):
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": client_key, "scope": "user.info.basic,video.publish",
        "response_type": "code", "redirect_uri": redirect_uri, "state": state})
    print("1. このURLをブラウザで開いて許可してください:\n", url)
    back = input("\n2. 許可後に移動した先のURLを丸ごと貼り付けてください:\n> ").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlparse(back).query)
    if q.get("state", [""])[0] != state:
        sys.exit("state が一致しません。やり直してください")
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": client_key, "client_secret": client_secret, "code": q["code"][0],
        "grant_type": "authorization_code", "redirect_uri": redirect_uri}, timeout=30).json()
    if "refresh_token" not in r:
        sys.exit(f"失敗: {r}")
    print("\nTIKTOK_CLIENT_KEY     =", client_key)
    print("TIKTOK_CLIENT_SECRET  =", client_secret)
    print("TIKTOK_REFRESH_TOKEN  =", r["refresh_token"])


def threads(app_secret, short_token):
    r = requests.get("https://graph.threads.net/access_token", params={
        "grant_type": "th_exchange_token", "client_secret": app_secret, "access_token": short_token}, timeout=30).json()
    if "access_token" not in r:
        sys.exit(f"失敗: {r}")
    print("\nTHREADS_ACCESS_TOKEN =", r["access_token"], f"\n（有効期限 約{r.get('expires_in', 0) // 86400}日）")


def instagram(app_secret, short_token):
    r = requests.get("https://graph.instagram.com/access_token", params={
        "grant_type": "ig_exchange_token", "client_secret": app_secret, "access_token": short_token}, timeout=30).json()
    token = r.get("access_token", short_token)  # 既に長期トークンならそのまま使う
    me = requests.get("https://graph.instagram.com/v23.0/me", params={"fields": "user_id,username", "access_token": token}, timeout=30).json()
    if "user_id" not in me:
        sys.exit(f"失敗: {r} {me}")
    print(f"\nアカウント: @{me.get('username')}")
    print("INSTAGRAM_ACCESS_TOKEN =", token)
    print("INSTAGRAM_USER_ID      =", me["user_id"])


if __name__ == "__main__":
    cmds = {"youtube": youtube, "tiktok": tiktok, "threads": threads, "instagram": instagram}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]](*sys.argv[2:])
