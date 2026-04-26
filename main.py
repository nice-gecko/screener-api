"""
main.py  ─  新高値スクリーナー FastAPI バックエンド
Railway にデプロイして KabuCheck の兄弟APIとして使う
"""

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
import os
import json
import time
from datetime import datetime, timedelta
from screener_core import run_screening, analyze_single, search_ticker_by_name

# ─────────────────────────────────────────────
# アプリ初期化
# ─────────────────────────────────────────────
app = FastAPI(
    title="新高値スクリーナー API",
    description="ヘッジファンドが使う新高値フィルター by KabuCheck",
    version="1.0.0",
)

# CORS設定（Vercelのフロントエンドからアクセスできるように）
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://kabucheck.vercel.app",
        "https://*.vercel.app",
        "http://localhost:3000",  # 開発用
        "http://localhost:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# キャッシュ（スクリーニング結果を1時間保持）
# ─────────────────────────────────────────────
_cache: dict = {
    "results": [],
    "timestamp": None,
    "ttl_seconds": 3600,  # 1時間
}

def get_cached_results() -> list:
    """キャッシュされたスクリーニング結果を返す。期限切れなら再実行。"""
    now = datetime.now()
    if (
        _cache["timestamp"] is None or
        (now - _cache["timestamp"]).seconds > _cache["ttl_seconds"]
    ):
        return []
    return _cache["results"]

def set_cache(results: list):
    _cache["results"] = results
    _cache["timestamp"] = datetime.now()

# ─────────────────────────────────────────────
# プラン確認（シンプルなAPIキー認証）
# ─────────────────────────────────────────────
FREE_LIMIT = 7  # 無料プランは上位5銘柄まで
PREMIUM_API_KEY = os.getenv("PREMIUM_API_KEY", "premium-secret-key")

def is_premium(x_api_key: Optional[str] = Header(None)) -> bool:
    return x_api_key == PREMIUM_API_KEY

# ─────────────────────────────────────────────
# リクエスト/レスポンスモデル
# ─────────────────────────────────────────────
class ScreeningParams(BaseModel):
    use_jp: bool = True
    use_us: bool = True
    min_score: int = 60
    max_pullback: float = 8.0
    min_vol: float = 1.5
    rsi_lo: float = 45.0
    rsi_hi: float = 80.0

class AnalyzeParams(BaseModel):
    ticker: str

# ─────────────────────────────────────────────
# エンドポイント
# ─────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "service": "新高値スクリーナー API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }

@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@app.get("/api/screen")
def screen(
    use_jp: bool = True,
    use_us: bool = True,
    min_score: int = 60,
    max_pullback: float = 8.0,
    min_vol: float = 1.5,
    rsi_lo: float = 45.0,
    rsi_hi: float = 80.0,
    x_api_key: Optional[str] = Header(None),
):
    """
    スクリーニング実行エンドポイント

    - 無料プラン: 上位5銘柄のみ返す
    - プレミアム: 全銘柄返す
    """
    premium = is_premium(x_api_key)

    # キャッシュ確認
    cached = get_cached_results()
    if cached:
        results = cached
    else:
        # スクリーニング実行（5〜10分かかる）
        results = run_screening(
            use_jp=use_jp, use_us=use_us,
            min_score=min_score, max_pullback=max_pullback,
            min_vol=min_vol, rsi_lo=rsi_lo, rsi_hi=rsi_hi,
        )
        set_cache(results)

    # 無料プランは上位5件のみ
    if not premium:
        results = results[:FREE_LIMIT]

    return {
        "success": True,
        "count": len(results),
        "is_premium": premium,
        "cached": bool(cached),
        "updated_at": _cache["timestamp"].isoformat() if _cache["timestamp"] else None,
        "results": results,
    }


@app.post("/api/screen")
def screen_post(
    params: ScreeningParams,
    x_api_key: Optional[str] = Header(None),
):
    """スクリーニング実行（POST版・条件指定あり）"""
    premium = is_premium(x_api_key)

    results = run_screening(
        use_jp=params.use_jp, use_us=params.use_us,
        min_score=params.min_score, max_pullback=params.max_pullback,
        min_vol=params.min_vol, rsi_lo=params.rsi_lo, rsi_hi=params.rsi_hi,
    )
    set_cache(results)

    if not premium:
        results = results[:FREE_LIMIT]

    return {
        "success": True,
        "count": len(results),
        "is_premium": premium,
        "results": results,
    }


@app.get("/api/analyze/{ticker}")
def analyze(
    ticker: str,
    x_api_key: Optional[str] = Header(None),
):
    """
    個別銘柄分析エンドポイント

    - 無料プラン: 基本情報のみ（スコア・パターン・価格）
    - プレミアム: 全情報（財務・100万円シナリオ・チャートデータ）
    """
    premium = is_premium(x_api_key)

    result = analyze_single(ticker)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"銘柄 '{ticker}' のデータを取得できませんでした"
        )

    if not premium:
        # 無料プランは基本情報のみ
        result = {
            "ticker":      result["ticker"],
            "name":        result["name"],
            "flag":        result["flag"],
            "market":      result["market"],
            "pattern":     result["pattern"],
            "score":       result["score"],
            "price":       result["price"],
            "currency":    result["currency"],
            "high_52w":    result["high_52w"],
            "pullback":    result["pullback"],
            "rsi":         result["rsi"],
            "passed":      result["passed"],
            "is_premium_required": True,
        }

    return {"success": True, "result": result}


@app.get("/api/search")
def search(q: str):
    """銘柄名・コードで候補を検索"""
    if not q or len(q) < 1:
        return {"results": []}
    candidates = search_ticker_by_name(q)
    return {
        "results": [
            {"ticker": t, "name": n} for t, n in candidates
        ]
    }


@app.get("/api/cache/status")
def cache_status():
    """キャッシュの状態を確認"""
    return {
        "has_cache": bool(_cache["results"]),
        "count": len(_cache["results"]),
        "timestamp": _cache["timestamp"].isoformat() if _cache["timestamp"] else None,
        "ttl_seconds": _cache["ttl_seconds"],
    }


@app.delete("/api/cache")
def clear_cache(x_api_key: Optional[str] = Header(None)):
    """キャッシュをクリア（プレミアムのみ）"""
    if not is_premium(x_api_key):
        raise HTTPException(status_code=403, detail="プレミアムプランが必要です")
    _cache["results"] = []
    _cache["timestamp"] = None
    return {"success": True, "message": "キャッシュをクリアしました"}
