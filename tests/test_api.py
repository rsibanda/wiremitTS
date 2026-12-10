"""API tests. Ids refer to the sample data in db/seed.sql:
customer 1 owns recipients 1 and 2; recipient 3 belongs to customer 2;
customer 4 has never sent a transfer; transfer 1 is PENDING, transfer 5 is PAID.
"""

import pytest


# ---------- GET /health ----------

def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_unreachable_database(client, monkeypatch):
    monkeypatch.setenv("DB_PORT", "1")  # nothing listens on port 1
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["status"] == "error"


# ---------- POST /transfers ----------

def test_create_transfer_calculates_fee_and_total(client):
    response = client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": 100})
    assert response.status_code == 201
    body = response.json()
    assert body["amount"] == "100.00"
    assert body["fee"] == "3.00"
    assert body["total"] == "103.00"
    assert body["status"] == "PENDING"
    assert body["customerId"] == 1 and body["recipientId"] == 1

    # It was really saved
    saved = client.get(f"/transfers/{body['id']}")
    assert saved.status_code == 200
    assert saved.json() == body


def test_create_transfer_applies_minimum_fee(client):
    response = client.post("/transfers", json={"customerId": 1, "recipientId": 2, "amount": 66.67})
    assert response.status_code == 201
    assert response.json()["fee"] == "2.00"
    assert response.json()["total"] == "68.67"


@pytest.mark.parametrize("amount", [10, 1000, "10.00", "999.99"])
def test_create_transfer_accepts_amount_limits(client, amount):
    response = client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": amount})
    assert response.status_code == 201


@pytest.mark.parametrize(
    "payload, expected_message",
    [
        ({"customerId": 1, "recipientId": 1, "amount": 9.99}, "between 10.00 and 1000.00"),
        ({"customerId": 1, "recipientId": 1, "amount": 1000.01}, "between 10.00 and 1000.00"),
        ({"customerId": 1, "recipientId": 1, "amount": -50}, "between 10.00 and 1000.00"),
        ({"customerId": 1, "recipientId": 1, "amount": 10.001}, "2 decimal places"),
        ({"customerId": 1, "recipientId": 1, "amount": "abc"}, "must be a number"),
        ({"customerId": 1, "recipientId": 1, "amount": True}, "must be a number"),
        ({"customerId": 1, "recipientId": 1}, "amount: Field required"),
        ({"customerId": "1", "recipientId": 1, "amount": 100}, "customerId"),
        ({"customerId": 1, "recipientId": 1, "amount": 100, "extra": 1}, "extra"),
        ({"customerId": 999, "recipientId": 1, "amount": 100}, "customer 999 does not exist"),
        ({"customerId": 1, "recipientId": 3, "amount": 100}, "recipient 3 does not belong to customer 1"),
    ],
)
def test_create_transfer_rejects_invalid_input(client, payload, expected_message):
    response = client.post("/transfers", json=payload)
    assert response.status_code == 400
    assert expected_message in response.json()["detail"]


def test_create_transfer_rejects_malformed_json(client):
    response = client.post(
        "/transfers", content="not json", headers={"content-type": "application/json"}
    )
    assert response.status_code == 400
    assert "valid JSON" in response.json()["detail"]


# ---------- GET /transfers/{id} ----------

def test_get_transfer(client):
    response = client.get("/transfers/5")
    assert response.status_code == 200
    assert response.json()["status"] == "PAID"
    assert response.json()["total"] == "1030.00"


def test_get_transfer_not_found(client):
    assert client.get("/transfers/9999").status_code == 404


def test_get_transfer_with_non_numeric_id(client):
    assert client.get("/transfers/abc").status_code == 400


# ---------- PATCH /transfers/{id}/cancel ----------

def test_cancel_pending_transfer(client):
    response = client.patch("/transfers/1/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    assert client.get("/transfers/1").json()["status"] == "CANCELLED"


def test_cancel_twice_returns_conflict(client):
    assert client.patch("/transfers/1/cancel").status_code == 200
    second = client.patch("/transfers/1/cancel")
    assert second.status_code == 409
    assert "CANCELLED" in second.json()["detail"]


@pytest.mark.parametrize("transfer_id", [5, 8, 10])  # PAID, FAILED, CANCELLED
def test_cancel_non_pending_transfer_returns_conflict(client, transfer_id):
    assert client.patch(f"/transfers/{transfer_id}/cancel").status_code == 409


def test_cancel_missing_transfer_returns_not_found(client):
    assert client.patch("/transfers/9999/cancel").status_code == 404


# ---------- GET /customers/{id}/transfers ----------

def test_list_customer_transfers_newest_first(client):
    response = client.get("/customers/1/transfers")
    assert response.status_code == 200
    transfers = response.json()["transfers"]
    assert [t["id"] for t in transfers] == [4, 1, 5, 6]
    assert all(t["customerId"] == 1 for t in transfers)
    created = [t["createdAt"] for t in transfers]
    assert created == sorted(created, reverse=True)


def test_list_customer_transfers_filtered_by_status(client):
    response = client.get("/customers/1/transfers", params={"status": "paid"})
    assert response.status_code == 200
    assert [t["id"] for t in response.json()["transfers"]] == [5, 6]


def test_list_customer_transfers_includes_new_transfer_first(client):
    created = client.post("/transfers", json={"customerId": 1, "recipientId": 2, "amount": 20}).json()
    transfers = client.get("/customers/1/transfers").json()["transfers"]
    assert transfers[0]["id"] == created["id"]


def test_list_transfers_for_customer_with_none(client):
    response = client.get("/customers/4/transfers")
    assert response.status_code == 200
    assert response.json()["transfers"] == []


def test_list_customer_transfers_invalid_status(client):
    response = client.get("/customers/1/transfers", params={"status": "DONE"})
    assert response.status_code == 400


def test_list_transfers_for_unknown_customer(client):
    assert client.get("/customers/9999/transfers").status_code == 404


# ---------- Docs ----------

def test_root_redirects_to_interactive_docs(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/docs"
    assert client.get("/docs").status_code == 200
