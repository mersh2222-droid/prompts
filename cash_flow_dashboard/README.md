# Cash Flow Dashboard

A small Flask service that monitors daily cash flow activity by reconciling
POS transactions against cash-register login/logout handling. Ships with a
SQLite schema, ingestion API, reconciliation queries, and a browser
dashboard (Chart.js).

## What it tracks

For every cashier shift the service computes:

```
expected_close = opening_float
               + cash_sales
               - cash_refunds
               - drops
               + pickups

variance       = counted_close - expected_close
```

Shifts whose `|variance| > tolerance` (default $2.00) are flagged. The
dashboard surfaces company-wide KPIs, a daily sales/variance time-series,
a cashier leaderboard (most-negative variance first), and a per-shift
reconciliation table with a date filter.

## Run it

```bash
cd cash_flow_dashboard
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py           # populate with 14 days of sample data
.venv/bin/python app.py            # http://127.0.0.1:5000
```

Open <http://127.0.0.1:5000>.

## Ingestion API

Point your POS and register software at these endpoints.

| Method | Path                                 | Purpose                           |
|--------|--------------------------------------|-----------------------------------|
| POST   | `/api/ingest/shift`                  | Cashier login / opening float     |
| POST   | `/api/ingest/shift/<id>/close`       | Cashier logout / counted drawer   |
| POST   | `/api/ingest/transaction`            | POS sale / refund / void          |
| POST   | `/api/ingest/movement`               | Cash drop or pickup               |

Example — start a shift, record a sale, close it:

```bash
curl -s -X POST localhost:5000/api/ingest/shift -H 'Content-Type: application/json' -d '{
  "register_id": 1, "cashier_id": 1,
  "login_at": "2026-04-20T09:00:00",
  "opening_float": 200,
  "business_date": "2026-04-20"
}'
# => {"shift_id": 57}

curl -s -X POST localhost:5000/api/ingest/transaction -H 'Content-Type: application/json' -d '{
  "shift_id": 57, "occurred_at": "2026-04-20T09:15:00",
  "kind": "sale", "tender": "cash", "amount": 24.50
}'

curl -s -X POST localhost:5000/api/ingest/shift/57/close -H 'Content-Type: application/json' -d '{
  "logout_at": "2026-04-20T17:00:00",
  "counted_close": 224.50
}'
```

## Read API (used by the dashboard)

| Path                         | Returns                                           |
|------------------------------|---------------------------------------------------|
| `/api/summary`               | Company-wide totals, flagged-shift count          |
| `/api/daily`                 | Per-day rollups for time-series charts            |
| `/api/cashiers`              | Cashier leaderboard ordered by variance           |
| `/api/shifts`                | All reconciled shifts                             |
| `/api/shifts?date=YYYY-MM-DD`| Shifts for one business date                      |

## Files

- `app.py` — Flask routes (ingest + read)
- `db.py` — SQLite schema, `SHIFT_RECON_SQL` CTE, rollup helpers
- `seed.py` — deterministic 14-day sample data generator
- `templates/dashboard.html`, `static/dashboard.js`, `static/style.css`
- `requirements.txt` — Flask only

## Config

- `CASH_FLOW_DB` — path to SQLite file (default `./cash_flow.db`)
- Tolerance for flagged shifts: `TOLERANCE` in `app.py`

## Next steps to productionize

- Swap SQLite for Postgres / BigQuery; keep `SHIFT_RECON_SQL` as a dbt model.
- Add auth + role-based views (cashier, manager, loss-prevention).
- Push real-time alerts for variances > threshold to Slack/Teams/email.
- Ship native connectors for Square / Clover / Toast / Lightspeed / NCR.
- Add PCI-DSS scoping: never store PAN; mask tender details at ingestion.
