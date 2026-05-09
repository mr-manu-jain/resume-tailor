"""FastAPI entrypoint.

Run locally with::

    uvicorn app.main:app --reload --host 127.0.0.1 --port 8787
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import applications, errors, tailor
from .config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

settings = get_settings()

app = FastAPI(
    title="reZOOMe",
    version="0.1.0",
    description=(
        "Local-first authorized ATS testing + LaTeX resume tailoring backend. "
        "All artifacts are stored under ./data/."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

errors.install(app)
app.include_router(tailor.router)
app.include_router(applications.router)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": "0.1.0",
        "llm": {
            "openai_configured": bool(settings.openai_api_key),
            "groq_configured": bool(settings.groq_api_key),
            "mock_fallback_active": not settings.has_any_llm_key,
        },
        "data_dir": str(settings.data_dir),
    }
