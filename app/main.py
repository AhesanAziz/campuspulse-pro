from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api import analytics, auth, evaluation, places, public, reports, sla, users, ws
from app.core.config import get_settings
from app.core.db import engine
from app.services import jobs


@asynccontextmanager
async def lifespan(_: FastAPI):
    await jobs.start()
    yield
    await jobs.stop()
    await engine.dispose()


app = FastAPI(title=get_settings().app_name, version="0.1.0", lifespan=lifespan)

API = "/api/v1"
for module in (auth, users, places, reports, public, analytics, sla, ws):
    app.include_router(module.router, prefix=API)
app.include_router(evaluation.router)


@app.get("/healthz", tags=["ops"])
async def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz", tags=["ops"])
async def readyz() -> dict:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ready"}
