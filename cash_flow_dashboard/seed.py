"""Generate deterministic sample data so the dashboard is populated on first run."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from db import cursor, init_db

random.seed(42)

STORES = [
    (1, "Downtown",   "America/New_York"),
    (2, "Airport",    "America/New_York"),
    (3, "Warehouse",  "America/Chicago"),
]
REGISTERS = [
    (1, 1, "Front-1"),
    (2, 1, "Front-2"),
    (3, 2, "Gate-A"),
    (4, 3, "Dock-1"),
]
CASHIERS = [
    (1, "Alex Rivera",  "C-1001"),
    (2, "Jamie Chen",   "C-1002"),
    (3, "Priya Patel",  "C-1003"),
    (4, "Sam Okafor",   "C-1004"),
    (5, "Morgan Lee",   "C-1005"),
]

DAYS = 14  # two weeks of history


def wipe() -> None:
    with cursor() as cur:
        for t in ("cash_movement", "pos_transaction", "shift",
                  "register", "cashier", "store"):
            cur.execute(f"DELETE FROM {t}")


def seed_refs() -> None:
    with cursor() as cur:
        cur.executemany("INSERT INTO store(id,name,timezone) VALUES (?,?,?)", STORES)
        cur.executemany("INSERT INTO register(id,store_id,label) VALUES (?,?,?)", REGISTERS)
        cur.executemany("INSERT INTO cashier(id,name,badge) VALUES (?,?,?)", CASHIERS)


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


def seed_activity() -> None:
    today = datetime.utcnow().date()
    for d in range(DAYS):
        business_date = (today - timedelta(days=DAYS - 1 - d)).isoformat()
        for reg_id, store_id, _label in REGISTERS:
            # one or two shifts per register per day
            shifts_today = random.choice([1, 2])
            shift_start_hour = 9
            for s in range(shifts_today):
                cashier = random.choice(CASHIERS)
                login = datetime.fromisoformat(business_date + f"T{shift_start_hour:02d}:00:00")
                logout = login + timedelta(hours=random.randint(6, 9))
                opening_float = random.choice([150, 200, 250])

                with cursor() as cur:
                    cur.execute(
                        """INSERT INTO shift(register_id, cashier_id, login_at,
                           logout_at, opening_float, business_date)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (reg_id, cashier[0], _iso(login), _iso(logout),
                         opening_float, business_date),
                    )
                    shift_id = cur.lastrowid

                txns = []
                cash_sales = 0.0
                card_sales = 0.0
                cash_refunds = 0.0
                n = random.randint(35, 90)
                for _ in range(n):
                    minutes_in = random.randint(1, max(1, int((logout - login).total_seconds() // 60) - 1))
                    ts = login + timedelta(minutes=minutes_in)
                    roll = random.random()
                    if roll < 0.05:
                        kind, tender, amount = "refund", random.choice(["cash","card"]), round(random.uniform(3, 40), 2)
                    elif roll < 0.08:
                        kind, tender, amount = "void", "other", 0.0
                    else:
                        kind = "sale"
                        tender = random.choices(["cash","card"], weights=[0.4, 0.6])[0]
                        amount = round(random.uniform(2, 75), 2)
                    txns.append((shift_id, _iso(ts), kind, tender, amount))
                    if kind == "sale" and tender == "cash":
                        cash_sales += amount
                    if kind == "sale" and tender == "card":
                        card_sales += amount
                    if kind == "refund" and tender == "cash":
                        cash_refunds += amount

                with cursor() as cur:
                    cur.executemany(
                        """INSERT INTO pos_transaction(shift_id, occurred_at, kind, tender, amount)
                           VALUES (?,?,?,?,?)""",
                        txns,
                    )

                # cash drops/pickups
                drops = 0.0
                pickups = 0.0
                movements = []
                if cash_sales > 300 and random.random() < 0.7:
                    drop_amt = round(cash_sales * random.uniform(0.3, 0.5), 2)
                    movements.append((shift_id, _iso(login + timedelta(hours=3)),
                                      "drop", drop_amt))
                    drops += drop_amt
                if random.random() < 0.15:
                    pu = round(random.uniform(20, 60), 2)
                    movements.append((shift_id, _iso(login + timedelta(hours=1)),
                                      "pickup", pu))
                    pickups += pu
                if movements:
                    with cursor() as cur:
                        cur.executemany(
                            """INSERT INTO cash_movement(shift_id, occurred_at, kind, amount)
                               VALUES (?,?,?,?)""",
                            movements,
                        )

                expected = opening_float + cash_sales - cash_refunds - drops + pickups
                # introduce occasional variances
                jitter_roll = random.random()
                if jitter_roll < 0.08:
                    jitter = round(random.uniform(-25, -3), 2)   # shortage
                elif jitter_roll < 0.12:
                    jitter = round(random.uniform(2, 12), 2)     # overage
                else:
                    jitter = round(random.uniform(-1.5, 1.5), 2) # normal noise
                counted = round(expected + jitter, 2)

                with cursor() as cur:
                    cur.execute(
                        "UPDATE shift SET counted_close=? WHERE id=?",
                        (counted, shift_id),
                    )

                shift_start_hour += random.choice([7, 8])
                if shift_start_hour > 15:
                    break


def main() -> None:
    init_db()
    wipe()
    seed_refs()
    seed_activity()
    print("Seeded sample data.")


if __name__ == "__main__":
    main()
