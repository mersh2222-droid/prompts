"""Flask app exposing the cash-flow dashboard and ingestion API."""

from __future__ import annotations

from datetime import datetime

from flask import Flask, abort, jsonify, render_template, request

from db import (
    cashier_variance,
    cursor,
    daily_totals,
    init_db,
    recon_all,
    recon_for_date,
)

TOLERANCE = 2.00  # dollar threshold for flagging a shift as a variance


def create_app() -> Flask:
    app = Flask(__name__)
    init_db()

    @app.get("/")
    def home():
        return render_template("dashboard.html")

    # --- Read endpoints used by the dashboard -------------------------------

    @app.get("/api/daily")
    def api_daily():
        return jsonify([dict(r) for r in daily_totals()])

    @app.get("/api/shifts")
    def api_shifts():
        business_date = request.args.get("date")
        rows = recon_for_date(business_date) if business_date else recon_all()
        out = []
        for r in rows:
            row = dict(r)
            row["flagged"] = abs(row["variance"]) > TOLERANCE
            out.append(row)
        return jsonify(out)

    @app.get("/api/cashiers")
    def api_cashiers():
        return jsonify([dict(r) for r in cashier_variance()])

    @app.get("/api/summary")
    def api_summary():
        rows = [dict(r) for r in recon_all()]
        total_cash_sales = sum(r["cash_sales"] for r in rows)
        total_card_sales = sum(r["card_sales"] for r in rows)
        total_variance = sum(r["variance"] for r in rows)
        flagged = sum(1 for r in rows if abs(r["variance"]) > TOLERANCE)
        return jsonify({
            "shift_count": len(rows),
            "total_cash_sales": round(total_cash_sales, 2),
            "total_card_sales": round(total_card_sales, 2),
            "total_variance": round(total_variance, 2),
            "flagged_shifts": flagged,
            "tolerance": TOLERANCE,
        })

    # --- Ingestion endpoints ------------------------------------------------

    @app.post("/api/ingest/shift")
    def ingest_shift():
        """Start a shift (cashier login)."""
        data = request.get_json(force=True) or {}
        required = ("register_id", "cashier_id", "login_at", "opening_float", "business_date")
        missing = [k for k in required if k not in data]
        if missing:
            abort(400, f"missing fields: {missing}")
        with cursor() as cur:
            cur.execute(
                """INSERT INTO shift(register_id, cashier_id, login_at,
                   opening_float, business_date)
                   VALUES (?, ?, ?, ?, ?)""",
                (data["register_id"], data["cashier_id"], data["login_at"],
                 data["opening_float"], data["business_date"]),
            )
            return jsonify({"shift_id": cur.lastrowid}), 201

    @app.post("/api/ingest/shift/<int:shift_id>/close")
    def close_shift(shift_id: int):
        """Close a shift with the counted drawer total (cashier logout)."""
        data = request.get_json(force=True) or {}
        logout_at = data.get("logout_at", datetime.utcnow().isoformat(timespec="seconds"))
        counted = data.get("counted_close")
        if counted is None:
            abort(400, "counted_close required")
        with cursor() as cur:
            cur.execute(
                "UPDATE shift SET logout_at=?, counted_close=? WHERE id=?",
                (logout_at, counted, shift_id),
            )
            if cur.rowcount == 0:
                abort(404, "shift not found")
        return jsonify({"ok": True})

    @app.post("/api/ingest/transaction")
    def ingest_transaction():
        data = request.get_json(force=True) or {}
        required = ("shift_id", "occurred_at", "kind", "tender", "amount")
        missing = [k for k in required if k not in data]
        if missing:
            abort(400, f"missing fields: {missing}")
        with cursor() as cur:
            cur.execute(
                """INSERT INTO pos_transaction(shift_id, occurred_at, kind, tender, amount)
                   VALUES (?, ?, ?, ?, ?)""",
                (data["shift_id"], data["occurred_at"], data["kind"],
                 data["tender"], data["amount"]),
            )
            return jsonify({"transaction_id": cur.lastrowid}), 201

    @app.post("/api/ingest/movement")
    def ingest_movement():
        data = request.get_json(force=True) or {}
        required = ("shift_id", "occurred_at", "kind", "amount")
        missing = [k for k in required if k not in data]
        if missing:
            abort(400, f"missing fields: {missing}")
        with cursor() as cur:
            cur.execute(
                """INSERT INTO cash_movement(shift_id, occurred_at, kind, amount)
                   VALUES (?, ?, ?, ?)""",
                (data["shift_id"], data["occurred_at"], data["kind"], data["amount"]),
            )
            return jsonify({"movement_id": cur.lastrowid}), 201

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
