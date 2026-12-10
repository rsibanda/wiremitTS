# Wiremit Transfers Service

First version of Wiremit's USD transfers service, built for the Graduate Trainee
(Engineering) take-home practical.

Customers send USD to recipients they have saved. Wiremit charges **3% of the
amount, with a minimum fee of USD 2.00**. The customer pays **amount + fee**.
Amounts must be between **USD 10.00 and USD 1,000.00**.

**Stack:** Python 3.13, FastAPI, PostgreSQL 16 (psycopg 3), pytest, Docker Compose, GitHub Actions.

## Where I chose to focus, and why

**Backend: a clean, well-validated API with thorough tests**, backed by a
database that protects its own data.

- Every input is validated, and every invalid request gets a `400` with a
  message that says which field is wrong and why.
- Money is never a float: `NUMERIC(12,2)` in the database, `Decimal` in Python,
  and strings like `"103.00"` in JSON.
- The database enforces the business rules too, not only the API: status values,
  the amount range, `total = amount + fee`, and (with a composite foreign key)
  that a transfer's recipient belongs to the same customer.
- Tests run against a real PostgreSQL database, not mocks.

## Project layout

```
app/
  main.py        API endpoints and the 400 error handler
  models.py      request validation and JSON formatting
  fees.py        fee calculation (Task 2)
  db.py          database settings (from environment variables)
db/
  schema.sql     tables, keys, constraints, indexes (Task 1)
  seed.sql       sample data
  queries.sql    the three reporting queries
tests/
  test_fees.py   unit tests for the fee function
  test_api.py    API tests (all five endpoints)
deploy/cloudflare/
  wrangler.jsonc Cloudflare Worker + container config
  src/index.js   Worker that forwards requests to the container
.github/workflows/
  ci.yml                 tests, Docker smoke test, deploy to Cloudflare
  reset-hosted-db.yml    reload schema + sample data into the hosted DB
Dockerfile, docker-compose.yml, .env.example
```

## How to start the service

You need Docker Desktop (or Docker Engine with Compose v2).

```bash
cp .env.example .env          # then change DB_PASSWORD in .env
docker compose up --build
```

This starts PostgreSQL, loads `db/schema.sql` and `db/seed.sql`, then starts the
API on http://localhost:8000 once the database is healthy.

- Health check: http://localhost:8000/health
- Interactive API docs (try every endpoint in the browser): http://localhost:8000/docs

To start again from a clean database (re-run schema and sample data):

```bash
docker compose down -v && docker compose up --build
```

> If port 5432 or 8000 is already in use on your machine, change `DB_PORT` or
> `API_PORT` in `.env`.

## API

| Method | Path | Success | Errors |
|---|---|---|---|
| GET | `/health` | `200 {"status": "ok"}` | `503` if the database can't be reached |
| POST | `/transfers` | `201` with the new PENDING transfer | `400` invalid input, unknown customer, or recipient not owned by the customer |
| GET | `/transfers/{id}` | `200` with the transfer | `404` not found, `400` non-numeric id |
| PATCH | `/transfers/{id}/cancel` | `200` with the CANCELLED transfer | `409` if not PENDING, `404` not found |
| GET | `/customers/{id}/transfers?status=` | `200` with the list, newest first | `404` unknown customer, `400` unknown status |

Example transfer:

```json
{
  "id": 13, "customerId": 1, "recipientId": 1,
  "amount": "100.00", "fee": "3.00", "total": "103.00", "currency": "USD",
  "status": "PENDING",
  "createdAt": "2026-12-10T07:42:26.133543+00:00",
  "updatedAt": "2026-12-10T07:42:26.133543+00:00"
}
```

Example error (`400`):

```json
{
  "detail": "amount: must be between 10.00 and 1000.00 USD",
  "errors": [{"field": "amount", "message": "must be between 10.00 and 1000.00 USD"}]
}
```

### Demo walkthrough (curl)

Sample data: customer 1 (Tendai Moyo) owns recipients 1 and 2; recipient 3
belongs to customer 2; customer 4 (Nyasha Dube) has never sent a transfer.

```bash
# Create a transfer (fee 3.00, total 103.00)
curl -X POST http://localhost:8000/transfers -H "Content-Type: application/json" \
  -d '{"customerId": 1, "recipientId": 1, "amount": 100}'

# Invalid: amount too small -> 400
curl -X POST http://localhost:8000/transfers -H "Content-Type: application/json" \
  -d '{"customerId": 1, "recipientId": 1, "amount": 5}'

# Invalid: recipient 3 belongs to another customer -> 400
curl -X POST http://localhost:8000/transfers -H "Content-Type: application/json" \
  -d '{"customerId": 1, "recipientId": 3, "amount": 50}'

# Get, cancel, cancel again (-> 409)
curl http://localhost:8000/transfers/1
curl -X PATCH http://localhost:8000/transfers/1/cancel
curl -X PATCH http://localhost:8000/transfers/1/cancel

# A customer's transfers, newest first, optionally filtered
curl http://localhost:8000/customers/1/transfers
curl "http://localhost:8000/customers/1/transfers?status=PAID"
```

On Windows PowerShell, use `curl.exe` instead of `curl`, or use the `/docs` page.

### Run the three SQL queries

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /queries.sql'
```

## How to run the tests

The API tests need PostgreSQL. They use a **separate `wiremit_test` database**
(created automatically and reloaded before every test), so they never change
your demo data.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

docker compose up -d db              # start only the database
# Use the values from your .env (bash shown; on PowerShell set $env:DB_PASSWORD etc.)
export DB_HOST=localhost DB_PORT=5432 DB_USER=wiremit DB_PASSWORD=change-me
pytest -v
```

`tests/test_fees.py` (fee unit tests) does not need a database:
`pytest tests/test_fees.py`.

CI (`.github/workflows/ci.yml`) runs on every push: the full test suite against
a PostgreSQL service container, then a build of the Docker stack with a smoke
test of `/health` and `POST /transfers`.

## Hosting (GitHub + Cloudflare + Neon)

Beyond the brief, the API is also hosted publicly:

```
GitHub push -> GitHub Actions (tests) -> wrangler deploy -> Cloudflare Worker -> container (our Dockerfile)
                                                                                      |
                                                                                      v
                                                                          Neon (hosted PostgreSQL)
```

- **Cloudflare Containers** runs the same Docker image as `docker compose`.
  A small Worker (`deploy/cloudflare/src/index.js`) forwards every request to it.
  The container sleeps after 15 minutes without traffic, so the first request
  after that takes a few seconds.
- **Neon** hosts PostgreSQL. The app reads its connection string from the
  `DATABASE_URL` Cloudflare secret.
- **GitHub Actions** deploys on every push to `main` after the tests pass
  (`deploy` job in `ci.yml`). If the Cloudflare secrets are not set, the job
  just skips, so the repo still works for anyone who clones it.

### One-time setup

1. **Neon:** create a free project at https://neon.tech and copy its connection
   string (it ends in `?sslmode=require`).
2. **Cloudflare:** Containers need the Workers Paid plan. Create an API token
   (My Profile > API Tokens > "Edit Cloudflare Workers" template) and note your
   Account ID (Workers & Pages overview page). Opening Workers & Pages once
   also sets up your free `workers.dev` subdomain.
3. **GitHub:** in the repo, Settings > Secrets and variables > Actions, add
   `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` and `DATABASE_URL`.
4. Actions tab > **Reset hosted database** > Run workflow, type `RESET`.
   This loads `schema.sql` and `seed.sql` into Neon (run it again before a demo
   for fresh sample data).
5. Push to `main`. The deploy job prints the URL, like
   `https://wiremit-transfers.<your-subdomain>.workers.dev`.

## Task 2: what was wrong with the fee function

```python
def calculate_fee(amount):
    fee = amount * 0.3      # 1. 30%, not 3%
    if fee < 2:
        fee == 2            # 2. comparison, not assignment: minimum never applied
    return round(fee)       # 3. rounds to whole dollars, cents are lost
                            # 4. floats: 66.67 * 0.03 = 2.0001000000000002
```

The fixed version is in `app/fees.py`: `Decimal`, rate `0.03`, round half-up to
cents, then `max(fee, 2.00)`. Tests cover the five cases in the brief plus edge
cases around the minimum and half-cent rounding.

## Assumptions

1. **Fee rounding:** 3% is rounded to the nearest cent, half-up
   (e.g. 150.50 gives 4.515, charged as 4.52), then the 2.00 minimum is applied.
2. **Amount limits are inclusive:** 10.00 and 1000.00 are both allowed.
   Amounts may have at most 2 decimal places; `10.001` is rejected, not rounded.
3. **Amount format:** the API accepts a JSON number (`100`, `66.67`) or a numeric
   string (`"100.00"`). Ids must be JSON integers. Unknown fields are rejected.
4. **Unknown customer or foreign recipient on POST gives 400**, as the brief
   groups these with invalid input. I give the same message whether the recipient
   doesn't exist or belongs to someone else, so the API doesn't reveal other
   customers' recipients.
5. **Unknown customer on `GET /customers/{id}/transfers` gives 404**; a known
   customer with no transfers gets `200` with an empty list.
6. **`?status=` is case-insensitive** (`paid` works) and must be one of the four statuses.
7. **Only PENDING transfers can be cancelled.** The check and the update are one
   SQL statement, so two simultaneous cancels can't both succeed.
8. **Query (b), "this month":** the calendar month in Harare time (Africa/Harare),
   counting **PENDING and PAID** transfers. FAILED and CANCELLED transfers are left
   out because no money moved and no fee was earned.
9. **Currency is USD only**, so it is not stored per transfer; the API returns
   `"currency": "USD"` for clarity.
10. **No authentication:** out of scope for this version. Customers and
    recipients are created through the sample data (there are no endpoints for them).
11. Sample data dates are relative to `now()` so query (a) and (b) always return
    rows, whenever the database is created.

## What I would do next

- Authentication, so customers can only see and cancel their own transfers.
- An `Idempotency-Key` header on `POST /transfers` so a retried request doesn't
  create two transfers.
- Pagination on `GET /customers/{id}/transfers`.
- Endpoints to create customers and recipients, and to move transfers to
  PAID / FAILED (with a status history table for auditing).
- Database migrations (e.g. Alembic) instead of a single `schema.sql`.
- A connection pool, structured logging and request ids.
- Move the Cloudflare container to the newer "Durable Object" scheduling
  policy (Wrangler warns that the default policy used here is deprecated).

## Not finished

Everything in Tasks 1 to 4 is done. I did not build a web or mobile front end;
the `/docs` page is used to try the API in a browser.
