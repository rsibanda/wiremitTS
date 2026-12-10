"""Wiremit transfers API."""

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse

from app.db import connection_info, get_connection
from app.fees import calculate_fee
from app.models import STATUSES, TransferCreate, transfer_to_json

app = FastAPI(title="Wiremit Transfers API", version="0.1.0")


@app.exception_handler(RequestValidationError)
def validation_error_handler(request: Request, exc: RequestValidationError):
    """Return 400 (not FastAPI's default 422) with a readable message per field."""
    errors = []
    for err in exc.errors():
        # loc looks like ("body", "amount") or ("path", "transfer_id")
        if err["type"] == "json_invalid":
            errors.append({"field": "body", "message": "request body must be valid JSON"})
            continue
        field = ".".join(str(part) for part in err["loc"][1:]) or str(err["loc"][0])
        message = err["msg"].removeprefix("Value error, ")
        errors.append({"field": field, "message": message})
    detail = "; ".join(f"{e['field']}: {e['message']}" for e in errors)
    return JSONResponse(status_code=400, content={"detail": detail, "errors": errors})


@app.get("/", include_in_schema=False)
def root():
    """Opening the base URL in a browser shows the interactive API docs."""
    return RedirectResponse(url="/docs")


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


@app.post("/transfers", status_code=201)
def create_transfer(body: TransferCreate, conn: psycopg.Connection = Depends(get_connection)):
    customer = conn.execute(
        "SELECT id FROM customers WHERE id = %s", (body.customerId,)
    ).fetchone()
    if customer is None:
        raise HTTPException(400, f"customer {body.customerId} does not exist")

    recipient = conn.execute(
        "SELECT id FROM recipients WHERE id = %s AND customer_id = %s",
        (body.recipientId, body.customerId),
    ).fetchone()
    if recipient is None:
        raise HTTPException(
            400, f"recipient {body.recipientId} does not belong to customer {body.customerId}"
        )

    fee = calculate_fee(body.amount)
    total = body.amount + fee
    row = conn.execute(
        """
        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
        VALUES (%s, %s, %s, %s, %s, 'PENDING')
        RETURNING *
        """,
        (body.customerId, body.recipientId, body.amount, fee, total),
    ).fetchone()
    return transfer_to_json(row)


@app.get("/transfers/{transfer_id}")
def get_transfer(transfer_id: int, conn: psycopg.Connection = Depends(get_connection)):
    row = conn.execute("SELECT * FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"transfer {transfer_id} not found")
    return transfer_to_json(row)


@app.patch("/transfers/{transfer_id}/cancel")
def cancel_transfer(transfer_id: int, conn: psycopg.Connection = Depends(get_connection)):
    # One atomic UPDATE with the status check in the WHERE clause: if two
    # requests race, only one can move PENDING -> CANCELLED.
    row = conn.execute(
        """
        UPDATE transfers
        SET status = 'CANCELLED', updated_at = now()
        WHERE id = %s AND status = 'PENDING'
        RETURNING *
        """,
        (transfer_id,),
    ).fetchone()
    if row is not None:
        return transfer_to_json(row)

    # Nothing updated: either the transfer doesn't exist or it isn't PENDING.
    existing = conn.execute(
        "SELECT status FROM transfers WHERE id = %s", (transfer_id,)
    ).fetchone()
    if existing is None:
        raise HTTPException(404, f"transfer {transfer_id} not found")
    raise HTTPException(
        409,
        f"transfer {transfer_id} is {existing['status']}; only PENDING transfers can be cancelled",
    )


@app.get("/customers/{customer_id}/transfers")
def list_customer_transfers(
    customer_id: int,
    status: str | None = None,
    conn: psycopg.Connection = Depends(get_connection),
):
    customer = conn.execute("SELECT id FROM customers WHERE id = %s", (customer_id,)).fetchone()
    if customer is None:
        raise HTTPException(404, f"customer {customer_id} not found")

    query = "SELECT * FROM transfers WHERE customer_id = %s"
    params: list = [customer_id]
    if status is not None:
        status = status.upper()  # accept ?status=pending as well as PENDING
        if status not in STATUSES:
            raise HTTPException(400, f"status must be one of {', '.join(STATUSES)}")
        query += " AND status = %s"
        params.append(status)
    # id breaks ties when two transfers share a timestamp, so order is stable.
    query += " ORDER BY created_at DESC, id DESC"

    rows = conn.execute(query, params).fetchall()
    return {"customerId": customer_id, "transfers": [transfer_to_json(r) for r in rows]}
