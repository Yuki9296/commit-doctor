"""Commit Doctor の Web アプリ本体（FastAPI）。

入力：git log のテキスト  →  処理：analyzer による採点  →  出力：JSON / 画面
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .analyzer import analyze
from .samples import SAMPLES

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Commit Doctor",
    description="git のコミットメッセージを 7 つの観点で採点し、改善案を返す健康診断アプリ",
    version="1.0.0",
)


class AnalyzeRequest(BaseModel):
    log: str = Field(..., description="git log の出力、または 1 行 1 件のコミットメッセージ")


@app.post("/api/analyze")
def api_analyze(req: AnalyzeRequest) -> JSONResponse:
    """コミットログを診断して結果を返す。"""
    result = analyze(req.log)
    return JSONResponse(result, status_code=200 if result.get("ok") else 400)


@app.get("/api/samples")
def api_samples() -> dict:
    """デモ用のサンプルログ一覧を返す。"""
    return {"samples": [{"id": k, **v} for k, v in SAMPLES.items()]}


@app.get("/api/health")
def api_health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
