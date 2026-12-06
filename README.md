# 競艇・競輪・競馬 会場別プレビュー 自動投稿ボット

毎朝、当日開催の会場から対象会場を選び、**会場の特徴・本日の注目点・ねらい目** の文章と画像／動画を自動生成して、
**X / Threads / Instagram / YouTube Shorts / TikTok** に時間をずらして投稿します。

## 全体の流れ

```
[7:00] 1. 生成（generate.yml）
   Claude が Web で当日の開催・出走表を調査 → 会場別に文章を作成（SNSごとに言い回しを変える）
   → 表現チェック（NGワード・URL・ハッシュタグ数）→ 画像/動画を作成 → 投稿予定（キュー）を作成
[7:30〜12:45 / 15分おき] 2. 投稿（post.yml）
   予定時刻が来たものを、1回の実行でSNSごとに1件だけ投稿
```

| SNS | 形式 | 使うメディア |
|---|---|---|
| X | 短文＋横長画像 | 1200×675 PNG |
| Threads | 会話調テキスト＋縦長画像 | 1080×1350 JPEG |
| Instagram | 見出し＋箇条書きキャプション＋縦長画像 | 1080×1350 JPEG |
| YouTube Shorts / TikTok | 縦型スライド動画（約15秒） | 1080×1920 MP4 |

## BAN・凍結を避けるための仕組み

| 対策 | 内容 |
|---|---|
| 公式APIのみ使用 | ブラウザ自動操作・非公式ツールは使わない（Xは非API自動化を永久凍結の対象にしている） |
| 同じ文章を使い回さない | SNSごとに文章・構成を変えて生成（Xは「同一・類似投稿」を禁止） |
| 投稿間隔と上限 | `config.json` でSNSごとに1日の上限・最小間隔を設定。時刻はランダムにずらす |
| 誇大表現のブロック | 「絶対」「必勝」「確実」「鉄板」「稼げる」「回収率〇%」「LINE登録」などを含む会場は**自動で投稿対象から除外** |
| 本文にURLを入れない | リンクはプロフィールに置く運用（外部リンクの連投はスパム判定されやすい） |
| ハッシュタグ数の制限 | X 2個、Threads 1個、Instagram 5個、動画 3個まで |
| 注意書きの自動付与 | 「20歳未満は購入不可」「予想は参考情報」を全投稿・全画像に入れる |
| エラー時は即停止 | 401/403/429 や「spam」「restricted」などのエラーが出たら、そのSNSはその日の投稿を停止（連打しない） |
| 二重投稿の防止 | 同じ日に生成をやり直すと止まる。投稿済みは記録して再投稿しない |
| 誤情報の防止 | 出走表で確認できた情報だけを使い、情報源URLのない会場は投稿しない |

### 手動で必ずやること
- **X**: プロフィール設定で「自動化」ラベル（Automated）を有効にする（API利用者の義務）
- **TikTok**: 自社サービスの宣伝を含むため「ブランドコンテンツ（自分のブランド）」として開示して投稿する設定にしています
- **各SNS**: プロフィールに「20歳以上対象」「予想は参考情報」を明記。予想を販売するなら特定商取引法の表記ページを用意する

## ⚠ SNSごとの注意（必読）

- **TikTok はギャンブルの宣伝を禁止しています**（合法の公営競技も区別なし。2026年11月にも再確認）。
  予想販売アカウントの投稿は規約違反と判断されるおそれが高いため、**初期設定では無効**です。
  有効にする場合は買い目なし・販売への誘導なしの「レース解説」に限るなど、リスクを理解したうえで自己責任で。
- **YouTube**: APIプロジェクトが監査（Audit）を通るまで、アップロードした動画は**非公開に固定**されます。
  公開するには Google の「YouTube API Services - Audit and Quota Extension Form」で監査を申請してください。初期設定では無効です。
- **TikTok**: 監査を通っていないアプリからの投稿は**非公開（自分のみ）**に限定されます。
- **Instagram**: 1日50件まで（API）。ビジネス/クリエイターアカウントが必要です。
- **Threads**: アクセストークンは60日で期限切れになるため、定期的に更新が必要です。
- 同じ内容を複数アカウントで投稿する運用は、どのSNSでもスパム扱いされやすいので避けてください。

## セットアップ

> 詳しい手順は **SETUP.md**（チェックリスト）を見てください。トークン取得は `tools/get_tokens.py` で行えます。

1. このフォルダを GitHub の **公開リポジトリ** にする
   （Instagram/Threads が画像を取りに来るため。画像は `media` ブランチに当日分だけ置き、毎日上書き）
2. **Settings → Secrets and variables → Actions** に登録（使わないSNSは登録不要＝自動でスキップ）

| Secret | 取得場所 |
|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com |
| `X_API_KEY` `X_API_SECRET` `X_ACCESS_TOKEN` `X_ACCESS_TOKEN_SECRET` | X Developer Portal（Read and Write 権限） |
| `THREADS_ACCESS_TOKEN` | Meta for Developers → Threads API（長期トークン） |
| `INSTAGRAM_ACCESS_TOKEN` `INSTAGRAM_USER_ID` | Meta for Developers → Instagram API with Instagram Login |
| `YOUTUBE_CLIENT_ID` `YOUTUBE_CLIENT_SECRET` `YOUTUBE_REFRESH_TOKEN` | Google Cloud Console（YouTube Data API v3、スコープ youtube.upload） |
| `TIKTOK_CLIENT_KEY` `TIKTOK_CLIENT_SECRET` `TIKTOK_REFRESH_TOKEN` | TikTok for Developers（Content Posting API、video.publish） |

| Variable | 値 |
|---|---|
| `DRY_RUN` | 最初は `true`（投稿せずログに表示）。確認後 `false` |

3. **Actions** タブで「1. 朝の生成」→「2. 投稿」を手動実行し、ログで内容を確認
4. 問題なければ `DRY_RUN` を `false` に。以降は毎朝自動

## 設定（config.json）

- `sports.*.venues`: `"auto"`（グレード・優勝戦などから自動選定）または `["住之江", "桐生"]` のように会場を指定
- `sports.*.max_venues`: 1競技あたりの会場数
- `include_picks`: 無料投稿に買い目を載せるか（初期値 `false`＝ねらい目まで）
- `cta_text`: Instagram・動画の締めの一言（URLは入れない）
- `post_window`: 投稿する時間帯（変える場合は `post.yml` の cron も合わせる）
- `platforms.*`: 有効/無効、1日の上限、最小間隔（分）

## ローカルで試す

```bash
pip install -r requirements.txt          # ほかに ffmpeg と日本語フォントが必要
python -m race_bot.main demo              # サンプルデータで画像/動画/投稿予定を作成（APIキー不要）
python -m race_bot.main status            # 投稿予定の一覧
DRY_RUN=true python -m race_bot.main post --force   # 投稿内容の確認
```
