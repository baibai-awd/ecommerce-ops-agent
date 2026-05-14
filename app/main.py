from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agent import EcommerceOpsAgent
from app.data_loader import load_data


BASE_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = BASE_DIR / "app" / "static"

app = FastAPI(
    title="EcomPilot Operations Agent",
    description="Ecommerce operations diagnosis agent with quantified business impact.",
    version="0.1.0",
)


@lru_cache(maxsize=1)
def get_agent() -> EcommerceOpsAgent:
    return EcommerceOpsAgent(load_data())


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ecommerce-ops-agent"}


@app.get("/api/dashboard")
def dashboard() -> dict:
    return get_agent().analyze()


@app.get("/api/report")
def report() -> dict[str, str]:
    return {"report": get_agent().analyze()["report"]}


if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")

