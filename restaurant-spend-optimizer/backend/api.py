"""HTTP API + the website. Run:  uvicorn backend.api:app --reload"""

from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import dummy_data
from .schema import ADS_COLUMNS, SCRAPE_COLUMNS, InputError
from .service import ENGINE

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
SAMPLE = ROOT / "data" / "sample"


@asynccontextmanager
async def lifespan(_app):
    _load_sample()
    yield


app = FastAPI(title="Restaurant spend optimizer", lifespan=lifespan)


def _guard(fn, *a, **k):
    try:
        return fn(*a, **k)
    except (InputError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))


def _load_sample():
    scrape = SAMPLE / "scrape.csv"
    if scrape.exists():
        ads = SAMPLE / "ads_log.csv"
        ENGINE.load(pd.read_csv(scrape), pd.read_csv(ads) if ads.exists() else None, source="sample data")


class CsvText(BaseModel):
    scrape_csv: str
    ads_csv: str | None = None


class PlanRequest(BaseModel):
    restaurant_id: str
    budget: float
    mode: str = "bold"
    max_cost_per_order: float | None = None
    platforms: list[str] | None = None


@app.get("/api/summary")
def summary():
    return _guard(ENGINE.summary)


@app.get("/api/columns")
def columns():
    return {"scrape": SCRAPE_COLUMNS, "ads": ADS_COLUMNS}


@app.get("/api/template/{name}", response_class=PlainTextResponse)
def template(name: str):
    if name == "scrape":
        return ",".join(SCRAPE_COLUMNS) + "\n2026-12-01,swiggy,R001,Example Dhaba,Koramangala,North Indian,1,4.2,1520,percent,40,100,199,380,32\n"
    if name == "ads":
        return ",".join(ADS_COLUMNS) + "\n2026-12-01,swiggy,R001,500\n"
    raise HTTPException(404)


@app.post("/api/data/upload")
async def upload(scrape: UploadFile = File(...), ads: UploadFile | None = File(None)):
    s = (await scrape.read()).decode("utf-8-sig")
    a = (await ads.read()).decode("utf-8-sig") if ads is not None else None
    return _guard(ENGINE.load_csv_text, s, a, f"upload: {scrape.filename}")


@app.post("/api/data/paste")
def paste(body: CsvText):
    return _guard(ENGINE.load_csv_text, body.scrape_csv, body.ads_csv, "pasted CSV")


@app.post("/api/data/dummy")
def dummy(seed: int = 7, days: int = 90):
    scrape, ads, _ = dummy_data.generate(seed=seed, days=days)
    return _guard(ENGINE.load, scrape, ads, f"dummy data (seed {seed})")


@app.get("/api/restaurants")
def restaurants():
    return _guard(ENGINE.restaurants)


@app.get("/api/model")
def model():
    return _guard(ENGINE.model_info)


@app.get("/api/timeline/{restaurant_id}/{platform}")
def timeline(restaurant_id: str, platform: str):
    return _guard(ENGINE.timeline, restaurant_id, platform)


@app.post("/api/plan")
def plan(req: PlanRequest):
    return _guard(ENGINE.plan, req.restaurant_id, req.budget, req.mode, req.max_cost_per_order, req.platforms)


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")
