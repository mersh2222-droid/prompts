"""SQLite schema, connection helpers, and reconciliation queries."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from typing import Iterator

DB_PATH = os.environ.get(
    "CASH_FLOW_DB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "cash_flow.db"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS store (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    timezone   TEXT NOT NULL DEFAULT 'UTC'
);

CREATE TABLE IF NOT EXISTS register (
    id         INTEGER PRIMARY KEY,
    store_id   INTEGER NOT NULL REFERENCES store(id),
    label      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cashier (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    badge      TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS shift (
    id               INTEGER PRIMARY KEY,
    register_id      INTEGER NOT NULL REFERENCES register(id),
    cashier_id       INTEGER NOT NULL REFERENCES cashier(id),
    login_at         TEXT    NOT NULL,
    logout_at        TEXT,
    opening_float    REAL    NOT NULL DEFAULT 0,
    counted_close    REAL,
    business_date    TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_shift_business_date ON shift(business_date);
CREATE INDEX IF NOT EXISTS idx_shift_register ON shift(register_id);
CREATE INDEX IF NOT EXISTS idx_shift_cashier ON shift(cashier_id);

CREATE TABLE IF NOT EXISTS pos_transaction (
    id             INTEGER PRIMARY KEY,
    shift_id       INTEGER NOT NULL REFERENCES shift(id),
    occurred_at    TEXT    NOT NULL,
    kind           TEXT    NOT NULL CHECK (kind IN ('sale','refund','void')),
    tender         TEXT    NOT NULL CHECK (tender IN ('cash','card','other')),
    amount         REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_txn_shift ON pos_transaction(shift_id);
CREATE INDEX IF NOT EXISTS idx_txn_occurred ON pos_transaction(occurred_at);

CREATE TABLE IF NOT EXISTS cash_movement (
    id             INTEGER PRIMARY KEY,
    shift_id       INTEGER NOT NULL REFERENCES shift(id),
    occurred_at    TEXT    NOT NULL,
    kind           TEXT    NOT NULL CHECK (kind IN ('drop','pickup')),
    amount         REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_move_shift ON cash_movement(shift_id);
"""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def cursor() -> Iterator[sqlite3.Cursor]:
    conn = get_conn()
    try:
        yield conn.cursor()
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    conn = get_conn()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


# ---------- Reconciliation ----------
#
# Expected close = opening_float
#                + cash sales
#                - cash refunds
#                - drops
#                + pickups
# Variance      = counted_close - expected_close
#   negative => short, positive => over

SHIFT_RECON_SQL = """
WITH txn AS (
    SELECT shift_id,
           SUM(CASE WHEN kind='sale'   AND tender='cash' THEN amount ELSE 0 END) AS cash_sales,
           SUM(CASE WHEN kind='refund' AND tender='cash' THEN amount ELSE 0 END) AS cash_refunds,
           SUM(CASE WHEN kind='sale'                     THEN amount ELSE 0 END) AS gross_sales,
           SUM(CASE WHEN kind='refund'                   THEN amount ELSE 0 END) AS refunds_total,
           SUM(CASE WHEN kind='void'                     THEN 1      ELSE 0 END) AS void_count,
           SUM(CASE WHEN kind='sale'   AND tender='card' THEN amount ELSE 0 END) AS card_sales
    FROM pos_transaction
    GROUP BY shift_id
),
mov AS (
    SELECT shift_id,
           SUM(CASE WHEN kind='drop'   THEN amount ELSE 0 END) AS drops,
           SUM(CASE WHEN kind='pickup' THEN amount ELSE 0 END) AS pickups
    FROM cash_movement
    GROUP BY shift_id
)
SELECT  s.id                AS shift_id,
        s.business_date     AS business_date,
        s.login_at          AS login_at,
        s.logout_at         AS logout_at,
        s.opening_float     AS opening_float,
        s.counted_close     AS counted_close,
        r.id                AS register_id,
        r.label             AS register_label,
        st.id               AS store_id,
        st.name             AS store_name,
        c.id                AS cashier_id,
        c.name              AS cashier_name,
        COALESCE(txn.cash_sales,0)    AS cash_sales,
        COALESCE(txn.cash_refunds,0)  AS cash_refunds,
        COALESCE(txn.gross_sales,0)   AS gross_sales,
        COALESCE(txn.refunds_total,0) AS refunds_total,
        COALESCE(txn.void_count,0)    AS void_count,
        COALESCE(txn.card_sales,0)    AS card_sales,
        COALESCE(mov.drops,0)         AS drops,
        COALESCE(mov.pickups,0)       AS pickups,
        (s.opening_float
            + COALESCE(txn.cash_sales,0)
            - COALESCE(txn.cash_refunds,0)
            - COALESCE(mov.drops,0)
            + COALESCE(mov.pickups,0)) AS expected_close,
        (COALESCE(s.counted_close,0)
            - (s.opening_float
                + COALESCE(txn.cash_sales,0)
                - COALESCE(txn.cash_refunds,0)
                - COALESCE(mov.drops,0)
                + COALESCE(mov.pickups,0))) AS variance
FROM shift s
JOIN register r ON r.id = s.register_id
JOIN store    st ON st.id = r.store_id
JOIN cashier  c  ON c.id = s.cashier_id
LEFT JOIN txn ON txn.shift_id = s.id
LEFT JOIN mov ON mov.shift_id = s.id
"""


def recon_for_date(business_date: str) -> list[sqlite3.Row]:
    sql = SHIFT_RECON_SQL + " WHERE s.business_date = ? ORDER BY store_name, register_label, login_at"
    with cursor() as cur:
        cur.execute(sql, (business_date,))
        return cur.fetchall()


def recon_all() -> list[sqlite3.Row]:
    sql = SHIFT_RECON_SQL + " ORDER BY business_date DESC, store_name, register_label"
    with cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def daily_totals() -> list[sqlite3.Row]:
    """Company-wide daily rollups for time-series charts."""
    sql = f"""
    WITH recon AS ({SHIFT_RECON_SQL})
    SELECT business_date,
           SUM(gross_sales)   AS gross_sales,
           SUM(cash_sales)    AS cash_sales,
           SUM(card_sales)    AS card_sales,
           SUM(refunds_total) AS refunds_total,
           SUM(void_count)    AS void_count,
           SUM(variance)      AS variance,
           SUM(CASE WHEN variance < -0.005 THEN 1 ELSE 0 END) AS short_shifts,
           SUM(CASE WHEN variance >  0.005 THEN 1 ELSE 0 END) AS over_shifts,
           COUNT(*)           AS shift_count
    FROM recon
    GROUP BY business_date
    ORDER BY business_date
    """
    with cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def cashier_variance() -> list[sqlite3.Row]:
    sql = f"""
    WITH recon AS ({SHIFT_RECON_SQL})
    SELECT cashier_id,
           cashier_name,
           COUNT(*)          AS shifts,
           SUM(variance)     AS total_variance,
           AVG(variance)     AS avg_variance,
           SUM(cash_sales)   AS cash_sales,
           SUM(void_count)   AS voids,
           SUM(refunds_total) AS refunds
    FROM recon
    GROUP BY cashier_id, cashier_name
    ORDER BY total_variance ASC
    """
    with cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()
