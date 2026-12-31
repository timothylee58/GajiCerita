from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from app.agent.pipeline import MissingCitation, run
from app.calc.models import CalcError, CalculationRequest

router = APIRouter(prefix="/api")
_hits: dict[str, deque] = defaultdict(deque)
LIMIT, WINDOW = 30, 60


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/calculate")
def calculate(body: CalculationRequest, request: Request) -> Response:
    _rate_limit(request.client.host if request.client else "?")
    try:
        result = run(body)
    except CalcError as exc:
        raise HTTPException(422, detail={"bm": exc.message_bm, "en": exc.message_en}) from exc
    except MissingCitation as exc:
        raise HTTPException(500, detail={"bm": "Rujukan korpus hilang.", "en": f"Missing corpus id: {exc}"}) from exc
    return Response(content=result.model_dump_json(), media_type="application/json")


def _rate_limit(ip: str) -> None:
    now = time.monotonic()
    hits = _hits[ip]
    while hits and now - hits[0] > WINDOW:
        hits.popleft()
    if len(hits) >= LIMIT:
        raise HTTPException(429, "Too many calculations. Wait a minute.")
    hits.append(now)
