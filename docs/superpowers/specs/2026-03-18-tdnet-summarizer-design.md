# TDNET適時開示まとめアプリ 設計書

## 概要

TDNETの適時開示情報を自動取得し、銘柄ごと・カテゴリ別に分類、LLMで要約してWebダッシュボードで閲覧・Discord/LINEで通知するアプリ。

## アーキテクチャ

### 構成: Python (FastAPI) + Next.js + PostgreSQL

```
┌─────────────┐     ┌──────────────┐     ┌────────────┐
│  Next.js     │────▶│  FastAPI      │────▶│ PostgreSQL │
│  Frontend    │◀────│  Backend      │◀────│            │
│  :3000       │     │  :8000        │     │  :5432     │
└─────────────┘     └──────┬───────┘     └────────────┘
                           │
                    ┌──────┴───────┐
                    │  Scheduler   │
                    │  (APScheduler)│
                    └──────┬───────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
         TDNETスクレイピング  LLM API    通知
                                    (Discord/LINE)
```

- Docker Composeで FastAPI / Next.js / PostgreSQL の3コンテナ
- FastAPI内でAPSchedulerを動かし、定期的にTDNETを巡回
- フロントからはFastAPIのREST APIを叩く

### 技術スタック

- **バックエンド**: Python 3.12, FastAPI, SQLAlchemy, Alembic, APScheduler, pdfplumber
- **フロントエンド**: Next.js (App Router), TypeScript, shadcn/ui, Tailwind CSS
- **DB**: PostgreSQL 16
- **LLM**: Claude API (初期実装、プロバイダー抽象化で差し替え可能)
- **実行環境**: Docker Compose (ローカル)

## データ取得・分類

### TDNETスクレイピング

- TDNETの適時開示一覧ページ (`https://www.release.tdnet.info/inbs/...`) からリリース一覧を取得
- 各リリースのメタ情報（銘柄コード、銘柄名、開示タイトル、日時、PDFリンク）を抽出
- PDFをダウンロードし、`pdfplumber`でテキスト抽出
- リクエスト間隔を1秒以上空け、適切なUser-Agentを設定（ポライトクローリング）
- 初回実装前にTDNETのrobots.txt・利用規約を確認し、制限があればRSSフィード等の代替手段に切り替える

### 分類ロジック

開示タイトルのキーワードマッチングで自動分類:

| カテゴリ | マッチキーワード例 |
|---|---|
| 決算短信 | `決算短信`, `四半期決算` |
| 業績予想 | `業績予想の修正`, `通期業績予想`, `上方修正`, `下方修正` |
| 配当 | `配当予想の修正`, `剰余金の配当`, `増配`, `減配` |
| 説明資料 | `説明資料`, `決算説明`, `プレゼンテーション` |
| その他 | 上記に該当しないもの |

- キーワードマッチで曖昧な場合はLLMで補助分類
- 分類ルールはDB or 設定ファイルで管理し、後から調整可能

## LLM要約

### 要約対象

- ウォッチリスト銘柄のリリースは全件要約
- それ以外は決算短信・業績予想修正・配当修正のみ要約
- 説明資料やその他はタイトルのみ一覧表示

### 要約の流れ

1. PDFからテキスト抽出
2. テキストが長い場合はチャンク分割
3. LLM APIに送信し、カテゴリに応じた構造化要約を生成

### カテゴリ別の要約テンプレート

- **決算短信**: 売上高・営業利益・経常利益・純利益（前年比）、進捗率、会社コメントの要点
- **業績予想修正**: 修正前後の数値比較、修正理由の要約
- **配当修正**: 修正前後の配当額、配当性向、修正理由
- **説明資料**: 要点3〜5行の箇条書き

### LLM設計

- 初期実装ではClaude API（構造化出力との相性が良い）
- LLMプロバイダーは抽象化し、後から差し替え可能にする
- APIキーは環境変数で管理

## データモデル

### 主要テーブル

```sql
-- 銘柄マスタ
CREATE TABLE stocks (
    id SERIAL PRIMARY KEY,
    code VARCHAR(5) NOT NULL UNIQUE,  -- 証券コード (TDNETは5桁表記)
    name VARCHAR(255) NOT NULL,       -- 銘柄名
    is_watchlist BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 開示情報
CREATE TABLE disclosures (
    id SERIAL PRIMARY KEY,
    tdnet_doc_id VARCHAR(100) UNIQUE,      -- TDNETドキュメントID (重複排除キー)
    stock_id INTEGER REFERENCES stocks(id),
    title VARCHAR(500) NOT NULL,           -- 開示タイトル
    category VARCHAR(50) NOT NULL,         -- 決算短信/業績予想/配当/説明資料/その他
    pdf_url TEXT,                           -- PDFリンク
    pdf_text TEXT,                          -- 抽出テキスト
    summary JSONB,                         -- LLM要約結果
    disclosed_at TIMESTAMPTZ NOT NULL,     -- 開示日時
    raw_html TEXT,                          -- 元データ保存用
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_disclosures_stock_disclosed ON disclosures(stock_id, disclosed_at);
CREATE INDEX idx_disclosures_category ON disclosures(category);
CREATE INDEX idx_disclosures_disclosed_at ON disclosures(disclosed_at);

-- 通知履歴
CREATE TABLE notification_logs (
    id SERIAL PRIMARY KEY,
    channel VARCHAR(20) NOT NULL,  -- discord / line
    sent_at TIMESTAMPTZ DEFAULT NOW(),
    payload JSONB                  -- 送信内容
);

-- 通知と開示の紐付け
CREATE TABLE notification_disclosures (
    notification_id INTEGER REFERENCES notification_logs(id),
    disclosure_id INTEGER REFERENCES disclosures(id),
    PRIMARY KEY (notification_id, disclosure_id)
);
```

- 全タイムスタンプは`TIMESTAMPTZ`を使用、アプリ内ではJSTで表示
- `tdnet_doc_id`のUNIQUE制約で重複取得を防止
- `pdf_text`と`summary`は大きくなるのでTEXT/JSONB型
- `summary`はJSON形式で、カテゴリ別の構造化データを保持
- `raw_html`は元データ保全用（スクレイピング再解析に備える）
- マイグレーション管理にはAlembicを使用

## Webダッシュボード

### 画面構成

**メイン画面 (当日の開示一覧):**
- 日付選択（デフォルトは当日）
- カテゴリ別タブ（決算短信 / 業績予想 / 配当 / 説明資料 / その他 / 全て）
- 銘柄ごとにグルーピングして表示
- ウォッチリスト銘柄はハイライト表示
- 各リリースに要約の展開/折りたたみ

**ウォッチリスト管理画面:**
- 銘柄コード or 銘柄名で検索・追加
- 登録済み銘柄の一覧・削除

**履歴検索画面:**
- 日付範囲、銘柄コード、カテゴリ、フリーワードで検索
- 過去の開示一覧と要約を閲覧

### UI方針

- シンプルで情報密度高め（金融情報なので装飾より視認性重視）
- shadcn/ui + Tailwind CSS
- レスポンシブ対応（PCメイン、スマホでも閲覧可能）

## 通知

### Discord

- Webhook URLを設定ファイル（環境変数）で管理
- Embed形式でリッチな通知（カテゴリ別に色分け）
- ウォッチリスト銘柄は要約付き、その他はタイトル一覧

### LINE

- LINE Messaging APIを使用（LINE Notifyは2025年3月に廃止済み）
- テキスト形式で要約を送信
- ウォッチリスト銘柄は要約付き、その他は件数サマリー

### 通知タイミング

- デフォルトでは毎日16:30に1日分をまとめて通知
- 設定で通知時刻は変更可能

### 通知の構成例 (Discord Embed)

```
📊 2026-03-18 適時開示まとめ

⭐ ウォッチリスト銘柄
━━━━━━━━━━━━━━━
【7203 トヨタ自動車】決算短信
売上高: 45兆円 (+5.2%)  営業利益: 5.3兆円 (+12.1%)
...要約...

📋 全銘柄サマリー
━━━━━━━━━━━━━━━
決算短信: 42件 / 業績予想修正: 15件 / 配当: 8件 / その他: 23件
```

## 定期実行・運用

### スケジュール

| ジョブ | 間隔 | 内容 |
|---|---|---|
| TDNETスクレイピング | 平日15分おき (9:00-18:00) | 新規リリースの取得・保存 |
| LLM要約 | 新規リリース検知時 | 未要約の開示を要約 |
| 通知送信 | 毎日16:30 (設定変更可) | 当日分のまとめを送信 |

### エラーハンドリング

- スクレイピング失敗時はリトライ（3回まで、指数バックオフ）
- LLM API失敗時は未要約としてマーク、次回ジョブで再試行
- 通知失敗は`notification_logs`に記録、ダッシュボードに表示

### Docker Compose構成

```yaml
services:
  backend:   # FastAPI + APScheduler
  frontend:  # Next.js
  db:        # PostgreSQL
```

- `backend`に永続ボリューム（PDFキャッシュ用）
- `db`に永続ボリューム（データ蓄積）
- `.env`でAPIキー・Webhook URL等を管理

## APIエンドポイント

| メソッド | パス | 概要 |
|---|---|---|
| GET | `/api/disclosures` | 開示一覧（日付・カテゴリ・銘柄でフィルタ） |
| GET | `/api/disclosures/{id}` | 開示詳細（要約含む） |
| GET | `/api/stocks` | 銘柄一覧 |
| GET | `/api/stocks/search` | 銘柄検索 |
| GET | `/api/watchlist` | ウォッチリスト一覧 |
| POST | `/api/watchlist` | ウォッチリストに追加 |
| DELETE | `/api/watchlist/{stock_id}` | ウォッチリストから削除 |
| GET | `/api/stats/daily` | 当日のカテゴリ別件数サマリー |
| GET | `/api/health` | ヘルスチェック |

## 将来的な拡張

- EDINET API連携（現アーキテクチャのスクレイパー層に新データソースを追加する形で対応可能）
- 追加の通知チャネル
- 銘柄スクリーニング・分析機能
