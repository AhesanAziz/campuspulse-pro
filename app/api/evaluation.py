import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

RESULTS = Path("data/eval/results.json")
PAGE = Path(__file__).resolve().parent.parent / "static" / "eval.html"

router = APIRouter(tags=["evaluation"])


@router.get("/api/v1/eval/results")
def results() -> dict:  # sync on purpose: FastAPI runs it in a thread (file I/O)
    """Latest offline evaluation (synthetic data), written by `python -m ml.evaluate`."""
    if not RESULTS.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run python -m ml.evaluate first")
    return json.loads(RESULTS.read_text(encoding="utf-8"))


@router.get("/eval", include_in_schema=False)
async def page() -> FileResponse:
    return FileResponse(PAGE)
