# セットアップ手順書（チェックリスト）

各サービスへのログインや本人確認が必要なため、ここはご本人の操作が必要です。
上から順に進めてください。**まず X と Threads だけ**で始め、慣れてから他を追加するのがおすすめです。

---

## 0. GitHub（必須・約10分）
- [ ] GitHub アカウントを作成（https://github.com/signup）
- [ ] 新しい**公開（Public）**リポジトリを作成（例: `race-sns-bot`）
- [ ] zip の中身をアップロード（リポジトリ画面の「Add file → Upload files」にフォルダの中身をドラッグ）
  - `.github` フォルダは隠しフォルダなので、見えない場合は表示設定を変えてアップロード
- [ ] Settings → Secrets and variables → Actions → **Variables** に `DRY_RUN` = `true` を追加

## 1. Claude API（必須・約5分）
- [ ] https://console.anthropic.com でアカウント作成 → 支払い設定 → API Keys で作成
- [ ] Secret `ANTHROPIC_API_KEY` に登録

## 2. X（約20分）
- [ ] https://developer.x.com で開発者登録（用途は「自分のアカウントでレース情報を自動投稿」と正直に記載）
- [ ] プロジェクトとアプリを作成 → User authentication settings で **Read and write** を選択
- [ ] Keys and tokens で API Key / Secret と Access Token / Secret を発行（**権限変更後に発行**すること）
- [ ] Secret に `X_API_KEY` `X_API_SECRET` `X_ACCESS_TOKEN` `X_ACCESS_TOKEN_SECRET` を登録
- [ ] **X のアカウント設定 → 自動化 で「Automated」ラベルを有効化**（必須）

## 3. Threads（約20分）
- [ ] https://developers.facebook.com でアプリを作成（ユースケース「Threads API にアクセス」）
- [ ] 権限 `threads_basic` `threads_content_publish` を追加し、自分の Threads アカウントをテスターに追加して承認
- [ ] 短期トークンを発行 → 自分のパソコンで次を実行して長期トークンに交換
  ```
  python tools/get_tokens.py threads <アプリシークレット> <短期トークン>
  ```
- [ ] Secret `THREADS_ACCESS_TOKEN` に登録

## 4. Instagram（約30分）
- [ ] Instagram をプロアカウント（ビジネス or クリエイター）に切り替え
- [ ] 上の Meta アプリに「Instagram API with Instagram Login」を追加、`instagram_business_basic` `instagram_business_content_publish` 権限
- [ ] トークン生成 → 次を実行
  ```
  python tools/get_tokens.py instagram <Instagramアプリシークレット> <トークン>
  ```
- [ ] Secret `INSTAGRAM_ACCESS_TOKEN` `INSTAGRAM_USER_ID` に登録

## 5. トークン自動更新（Threads/Instagram を使うなら推奨・約5分）
- [ ] GitHub → Settings（個人）→ Developer settings → Fine-grained tokens で作成
  - 対象: このリポジトリだけ / 権限: **Secrets: Read and write**
- [ ] Secret `GH_PAT` に登録 → 以後、週1回自動で更新（60日の失効を防ぐ）

## 6. YouTube（任意・審査が必要）
- [ ] Google Cloud Console でプロジェクト作成 → YouTube Data API v3 を有効化
- [ ] OAuth 同意画面を設定 → 認証情報で「デスクトップアプリ」の OAuth クライアントを作成し JSON をダウンロード
- [ ] 自分のパソコンで実行
  ```
  pip install google-auth-oauthlib
  python tools/get_tokens.py youtube <ダウンロードしたJSON>
  ```
- [ ] Secret `YOUTUBE_CLIENT_ID` `YOUTUBE_CLIENT_SECRET` `YOUTUBE_REFRESH_TOKEN` に登録
- [ ] **監査が通るまで動画は非公開になる**ため「YouTube API Services - Audit and Quota Extension Form」で申請
- [ ] `config.json` の `youtube.enabled` を `true` に

## 7. TikTok（非推奨）
TikTok はギャンブルの宣伝を禁止しており、予想販売アカウントは規約違反と判断されるおそれが高いです。
使う場合は developers.tiktok.com でアプリ作成（Content Posting API、`video.publish`）→ 監査申請 →
`python tools/get_tokens.py tiktok <client_key> <client_secret> <redirect_uri>` → Secret 登録 → `config.json` で有効化。

---

## 動作確認
1. GitHub の **Actions** タブ → 「1. 朝の生成」→ Run workflow
2. 終わったら「2. 投稿」→ Run workflow → ログに `[DRY RUN]` で投稿予定の文章が出ることを確認
3. 数日間、内容を確認 → 問題なければ Variables の `DRY_RUN` を `false` に変更

## 運用中のチェック
- Actions のメール通知（失敗時）を確認
- `state/日付/queue.json` に投稿結果・エラーが記録される。`halted` に入ったSNSは何か警告が出ているので、そのSNSのアプリで通知を確認
