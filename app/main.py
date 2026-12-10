"""Wiremit transfers API."""

import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.db import connection_info

app = FastAPI(title="Wiremit Transfers API", version="0.1.0")


@app.get("/health")
def health():
    """Return ok if the API is up and the database answers a simple query."""
    try:
        with psycopg.connect(connection_info()) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "detail": "database is unreachable"},
        )
    return {"status": "ok"}
