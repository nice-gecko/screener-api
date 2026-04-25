# 新高値スクリーナー API

FastAPI製のバックエンドAPI。Railwayにデプロイして使います。

## ファイル構成

```
├── main.py           # FastAPIアプリ本体
├── screener_core.py  # スクリーニングロジック
├── requirements.txt  # 依存ライブラリ
├── Procfile          # Railway用起動コマンド
└── README.md
```

## Railwayへのデプロイ手順

### STEP 1｜GitHubリポジトリを作成

1. https://github.com で新しいリポジトリを作成
   - 名前: `screener-api`
   - Private推奨

2. ファイルをアップロード（4ファイル全部）

### STEP 2｜Railwayにデプロイ

1. https://railway.app にアクセス
2. GitHubアカウントでログイン
3. 「New Project」→「Deploy from GitHub repo」
4. `screener-api` を選択
5. 「Deploy」をクリック

### STEP 3｜環境変数を設定

Railwayのプロジェクト設定 → Variables に以下を追加：

```
PREMIUM_API_KEY = （任意の長い文字列。例: sk-premium-xxxxxxxxxxxx）
```

### STEP 4｜URLを確認

デプロイ完了後、以下のようなURLが発行されます：
```
https://screener-api-production-xxxx.up.railway.app
```

このURLをNext.jsのフロントエンドの環境変数に設定します。

## APIエンドポイント

| エンドポイント | 説明 | 認証 |
|---|---|---|
| `GET /` | APIの状態確認 | 不要 |
| `GET /health` | ヘルスチェック | 不要 |
| `GET /api/screen` | スクリーニング実行 | 任意（プレミアムで全件） |
| `GET /api/analyze/{ticker}` | 個別銘柄分析 | 任意（プレミアムで全情報） |
| `GET /api/search?q=` | 銘柄検索 | 不要 |
| `GET /api/cache/status` | キャッシュ確認 | 不要 |
| `DELETE /api/cache` | キャッシュクリア | プレミアムのみ |

## プレミアム認証

リクエストヘッダーに `X-Api-Key: {PREMIUM_API_KEY}` を付けるとプレミアム扱いになります。

## 無料/プレミアムの違い

| 機能 | 無料 | プレミアム |
|---|---|---|
| スクリーニング結果 | 上位5銘柄 | 全銘柄 |
| 個別銘柄分析 | 基本情報のみ | 全情報（財務・シナリオ・チャート） |

## ローカルで動かす場合

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

http://localhost:8000/docs でSwagger UIが開きます。
