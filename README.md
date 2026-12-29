# Discord タスク管理Bot

Discord の複数チャンネルを監視し、投稿されたメッセージを AI（Claude）が解析してタスクの完了・追加を自動処理します。毎週日曜朝に AI 生成の進捗レポートを Discord に投稿します。

- **ホスティング**: Fly.io（無料〜$5/月）
- **AI エンジン**: Claude Haiku（$1〜3/月）
- **データストア**: Google Sheets（無料）
- **合計目安**: $1〜$8/月

---

## システム構成

```mermaid
graph TD
    subgraph Discord["Discord サーバー "ちびT インターナショナル""]
        CH1["#タスク管理"]
        CH2["#一般"]
        CH3["#メカ"]
        CH4["#制御"]
        CH5["#回路"]
        REPORT["#一般（レポート投稿）"]
    end

    subgraph Fly["Fly.io（nrt リージョン）"]
        BOT["bot.py\nDiscord クライアント"]
        AI["ai_agent.py\nClaude Haiku"]
        SCHED["scheduler.py\nAPScheduler（毎週日曜 09:00 JST）"]
    end

    subgraph Sheets["Google Sheets"]
        DB[("タスク一覧\nID / タスク名 / 分類\n優先度 / 期限 / 担当者\nステータス / 更新日時")]
    end

    CH1 -->|メッセージ| BOT
    CH2 -->|メッセージ| BOT
    CH3 -->|メッセージ| BOT
    CH4 -->|メッセージ| BOT
    CH5 -->|メッセージ| BOT

    BOT -->|テキスト解析依頼| AI
    AI -->|action + タスク情報| BOT

    BOT -->|ステータス更新 / 行追加| DB
    SCHED -->|未完了タスク取得| DB
    SCHED -->|レポート生成依頼| AI
    AI -->|Markdown レポート| SCHED
    SCHED -->|週次投稿| REPORT
    BOT -->|返信（✅ / 📝）| CH1
```

---

## メッセージ処理フロー

```mermaid
flowchart TD
    MSG(["メッセージ受信"])
    CHECK{"監視チャンネル？\n（TASK_CHANNELS）"}
    SKIP(["スルー"])
    PARSE["ai_agent.py\nClaude で解析\n→ JSON を取得"]

    COMPLETE{"action =\ncomplete?"}
    INPROG{"action =\nin_progress?"}
    ADD{"action =\nadd?"}
    NONE(["何もしない\n（雑談等）"])

    FIND_C["sheets.py\nタスク名で部分一致検索"]
    UPD_C["ステータス → 完了\n更新日時を記録"]
    REPLY_C["✅ 完了メッセージ返信"]
    ERR_C["⚠️ 未発見エラー返信"]

    FIND_I["sheets.py\nタスク名で部分一致検索"]
    UPD_I["ステータス → 進行中\n更新日時を記録"]
    REPLY_I["🔄 進行中メッセージ返信"]

    BUILD["タスク情報を辞書構築\n（名前/分類/優先度/期限/担当者）"]
    APPEND["sheets.py\n末尾に新規行を追加\nID を自動採番（T0001…）"]
    REPLY_A["📝 登録完了メッセージ返信"]

    MSG --> CHECK
    CHECK -->|対象外| SKIP
    CHECK -->|対象| PARSE
    PARSE --> COMPLETE
    COMPLETE -->|Yes| FIND_C
    COMPLETE -->|No| INPROG
    INPROG -->|Yes| FIND_I
    INPROG -->|No| ADD
    ADD -->|Yes| BUILD
    ADD -->|No| NONE
    FIND_C -->|見つかった| UPD_C --> REPLY_C
    FIND_C -->|見つからない| ERR_C
    FIND_I --> UPD_I --> REPLY_I
    BUILD --> APPEND --> REPLY_A
```

---

## プロジェクト構成

```txt
discord-task-bot/
├── src/
│   ├── __init__.py
│   ├── bot.py          # Discord イベント処理・起動エントリポイント
│   ├── ai_agent.py     # Claude API 呼び出し・メッセージ解析・レポート生成
│   ├── sheets.py       # Google Sheets CRUD 操作
│   ├── scheduler.py    # 週次リマインド（APScheduler）
│   └── config.py       # 環境変数・定数管理
├── Dockerfile          # python:3.11-slim ベース
├── fly.toml            # Fly.io デプロイ設定（nrt リージョン）
├── requirements.txt    # 依存パッケージ
├── credentials.json    # Google サービスアカウントキー（git 管理外）
└── .env.example        # 環境変数テンプレート
```

### モジュール依存関係

```mermaid
graph LR
    BOT["bot.py"]
    AI["ai_agent.py"]
    SH["sheets.py"]
    SC["scheduler.py"]
    CF["config.py"]

    BOT --> AI
    BOT --> SH
    BOT --> SC
    BOT --> CF
    SC --> SH
    SC --> AI
    SC --> CF
    AI --> CF
    SH --> CF
```

---

## Google スプレッドシート構造

| 列 | 内容 | 例 |
| --- | --- | --- |
| A | ID（自動採番） | T0001 |
| B | タスク名 | 磁気エンコーダのホルダー作り直し |
| C | 分類 | メカ / 制御 / 回路 / IoT / その他 |
| D | 優先度 | 高 / 中 / 低 |
| E | 期限 | 2025/12/31 |
| F | 担当者 | tomohiro kusu |
| G | ステータス | 中止 / 未着手 / 進行中 / 完了 |
| H | 進捗 | 2025/11/25：発注 <BR> 2025/11/25：部品到着 <BR> 2025/12/20：取付完了 |
| I | 更新日時 | 2026/03/14 09:00 |

> スプレッドシートの 1 行目に上記ヘッダーを手動で入力してください。

---

## 使い方

### タスクの完了報告（監視チャンネルに投稿）

```txt
○○機能の実装 完了しました
バグ修正レビュー終わった done
```

Bot が返信します：
> ✅ **○○機能の実装** を「完了」に更新しました！

### タスクの進捗更新

```txt
○○タスク着手します
バグ修正レビュー 進行中
```

### タスクの新規追加

```txt
追加: 決算レポート作成、期限2026/03/31、担当Tomo、優先度高
タスク: バグ修正レビュー 来週中
```

Bot が返信します：
> 📝 **決算レポート作成** を登録しました！  
> 　ID: `T0005` ／ 優先度: 高 ／ 期限: 2026/03/31 ／ 担当: Tomo

### 週次レポート（自動）

毎週日曜 09:00 JST に `REPORT_CHANNEL` へ自動投稿されます。

```txt
【週次タスクリマインド】2026/03/16

未完了タスク 5件 / 担当: Tomo(3件) Sato(2件)

⚠️ [高] 決算レポート作成 — Tomo / 期限 3/18（2日後）
　 [高] API 設計レビュー — Sato / 期限 3/21
　 [中] ドキュメント更新 — Tomo / 期限 未設定

_週次リマインド from タスクBot_
```

---

## セットアップ手順

### 1. Discord Bot 作成

1. [Discord Developer Portal](https://discord.com/developers/applications) にアクセス
2. **New Application** → 名前を入力して作成
3. **Bot** タブ → **Reset Token** でトークンをコピー（一度しか表示されません）
4. **Privileged Gateway Intents** で `MESSAGE CONTENT INTENT` を有効化
5. **OAuth2 → URL Generator** で以下を選択してサーバーに招待
   - Scopes: `bot`
   - Permissions: `メッセージを管理`, `チャンネルを表示`, `メッセージを送る`, `メッセージ履歴を読む`

### 2. Google Sheets + サービスアカウント

```mermaid
sequenceDiagram
    participant You as あなた
    participant GCloud as Google Cloud Console
    participant Sheet as Google Sheets
    participant Bot as credentials.json

    You->>GCloud: Sheets API を有効化
    You->>GCloud: サービスアカウント作成
    GCloud-->>You: credentials.json ダウンロード
    You->>Sheet: スプレッドシート新規作成（ヘッダー入力）
    You->>Sheet: サービスアカウントのメールを「編集者」として共有
    You->>Bot: プロジェクトルートに配置
```

### 3. 環境変数の設定

```bash
cp .env.example .env
# .env を編集して各値を入力
```

`.env.example` の内容：

```dotenv
DISCORD_TOKEN=your_discord_bot_token_here
TASK_CHANNELS=task-todo,task-dev,task-ops   # カンマ区切り（空=全チャンネル）
REPORT_CHANNEL=general                      # 週次レポートの投稿先
ANTHROPIC_API_KEY=your_anthropic_api_key_here
SPREADSHEET_ID=your_spreadsheet_id_here
SHEET_NAME=タスク一覧
CREDENTIALS_FILE=credentials.json
```

### 4. Fly.io へデプロイ

```bash
# flyctl のインストール（未インストールの場合）
# https://fly.io/docs/hands-on/install-flyctl/

# ログイン
flyctl auth login

# アプリ初期化（fly.toml の app 名が自動設定されます）
flyctl launch --no-deploy

# .env の内容をシークレットとして一括登録（自動）
# Bash
flyctl secrets import < .env

# PowerShell
Get-Content .env | flyctl secrets import

# credentials.json の内容を環境変数シークレットとして登録
# Bash
flyctl secrets set GOOGLE_CREDENTIALS="$(cat credentials.json)"

# PowerShell
flyctl secrets set GOOGLE_CREDENTIALS="$(Get-Content -Raw .\credentials.json)"

# デプロイ
flyctl deploy --ha=false

# ログ確認
flyctl logs
```

`flyctl launch` 実行中に次のエラーが出た場合:

```txt
Your account has been marked as high risk.
```

Fly.io 側でアカウント確認が必要です。`https://fly.io/high-risk-unlock` で解除後、
次を再実行してください。

```bash
# アプリ作成（未作成の場合）
flyctl launch --no-deploy

# アプリが存在するか確認
flyctl apps list
```

`Could not find App "..."` が出る場合は、アプリ作成が完了していない状態です。
先に `flyctl launch --no-deploy` を成功させてから `flyctl secrets import` を実行してください。

Google 認証情報は `GOOGLE_CREDENTIALS`（JSON文字列）として環境変数に保持され、
`src/sheets.py` で直接読み込まれます。

`.env` は `KEY=VALUE` 形式で、行末のインラインコメント（`# ...`）を付けないでください。

> **重要**: `credentials.json` は `.gitignore` に追加してください。

---

## API キーを使わない認証（ワークロード ID フェデレーション）

Fly.io のマシンが発行する OIDC トークンで Claude API を認証します。期限切れする API キーの管理が不要になります。

1. 本番マシンで ID トークンのクレームを確認（トークン本体は表示されません）

   ```bash
   fly ssh console -a discord-task-bot -C "sh -c 'cd /app && python -m src.claude_client'"
   ```

2. [Claude Console の Workload identity](https://platform.claude.com/keys/workload-identity) で **Connect workload** → **Custom OIDC** を選び、次を設定
   - Issuer URL: 上で表示された `iss`
   - Subject: `sub` は `組織:アプリ:マシン名` の形式なので、マシン名部分を `*` にする（例: `my-org:discord-task-bot:*`）
   - Audience: `https://api.anthropic.com`
   - Scope: `workspace:inference`
3. 発行された ID をシークレットに登録

   ```bash
   fly secrets set ANTHROPIC_FEDERATION_RULE_ID=fdrl_xxx ANTHROPIC_ORGANIZATION_ID=xxx -a discord-task-bot
   ```

   サービスアカウント ID（`ANTHROPIC_SERVICE_ACCOUNT_ID`）は任意です。規則が複数のワークスペースを対象にする場合は `ANTHROPIC_WORKSPACE_ID` も必要です。
4. 投稿への返信を確認できたら、API キーを削除し、Console 側でも無効化

   ```bash
   fly secrets unset ANTHROPIC_API_KEY -a discord-task-bot
   ```

ローカル実行では従来どおり `.env` の `ANTHROPIC_API_KEY` を使います。

---

## コスト目安（月額）

| 項目 | 無料枠 | 超過時 |
| --- | --- | --- |
| Fly.io shared-cpu-1x 256MB | 3台まで無料 | $5/月〜 |
| Google Sheets API | 500 req/日 | 無料のまま使用可 |
| Claude API (Haiku) | なし | 入力 $0.10・出力 $0.50/100万トークン |
| **合計** | **$0〜** | **$1〜$8/月** |

Claude Haiku の消費トークン目安（1ヶ月）:

- メッセージ解析 × 200回 → 約 60,000 トークン
- 週次レポート生成 × 4回 → 約 8,000 トークン
- 合計: **約 70,000 トークン ≒ $0.05 未満**（ほぼ無視できるコスト）

---

## 依存パッケージ

| パッケージ | バージョン | 用途 |
| --- | --- | --- |
| discord.py | 2.3.2 | Discord Bot フレームワーク |
| anthropic | 2.25.0 | Claude API クライアント |
| google-api-python-client | 2.143.0 | Google Sheets API |
| google-auth | 2.34.0 | Google 認証 |
| APScheduler | 3.10.4 | 週次スケジューラ |
| python-dotenv | 1.0.1 | 環境変数読み込み |
