#!/usr/bin/env python3
"""
Lightweight Flask API server for the signup dashboard.
Serves the dashboard HTML and provides the /api/signups endpoint.
"""

from flask import Flask, jsonify, request, send_from_directory
from datetime import datetime, timedelta
import mysql.connector
import os

app = Flask(__name__)

# ─────────────────────────────────────────────
# CONFIGURATION — update these values
# ─────────────────────────────────────────────
DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",
    "password": "",        # your MySQL root password
    "database": "signup",
}
DASHBOARD_DIR = os.path.dirname(os.path.abspath(__file__))
# ─────────────────────────────────────────────


def get_conn():
    return mysql.connector.connect(**DB_CONFIG)


@app.route("/")
def index():
    return send_from_directory(DASHBOARD_DIR, "dashboard.html")


@app.route("/api/signups")
def signups():
    date_from_str = request.args.get("from")
    date_to_str   = request.args.get("to")

    if not date_from_str or not date_to_str:
        return jsonify({"error": "Missing from/to parameters"}), 400

    try:
        date_from = datetime.strptime(date_from_str, "%Y-%m-%d")
        date_to   = datetime.strptime(date_to_str,   "%Y-%m-%d") + timedelta(days=1)
    except ValueError:
        return jsonify({"error": "Invalid date format, use YYYY-MM-DD"}), 400

    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)

        # Summary
        cur.execute("""
            SELECT
                COUNT(*)                                        AS total_signups,
                SUM(is_verified  = 1)                     AS verified_users,
                SUM(is_active    = 1)                     AS active_users,
                SUM(exhausted_free_trial = 1)             AS exhausted_trial,
                SUM(subscription_id IS NOT NULL)               AS has_subscription
            FROM users
            WHERE created_at >= %s AND created_at < %s
        """, (date_from, date_to))
        summary = cur.fetchone()
        # Convert Decimal to int for JSON
        summary = {k: int(v) if v is not None else 0 for k, v in summary.items()}

        # Daily trend
        cur.execute("""
            SELECT
                DATE(created_at)           AS signup_date,
                COUNT(*)                   AS total,
                SUM(is_verified = 1)  AS verified,
                SUM(is_active   = 1)  AS active
            FROM users
            WHERE created_at >= %s AND created_at < %s
            GROUP BY DATE(created_at)
            ORDER BY signup_date DESC
        """, (date_from, date_to))
        trend = cur.fetchall()
        trend = [{k: (str(v) if hasattr(v, 'isoformat') else int(v) if v is not None else 0)
                  for k, v in row.items()} for row in trend]

        # User details
        cur.execute("""
            SELECT
                id,
                first_name,
                last_name,
                username                                                         AS email,
                phone_number,
                CASE WHEN is_verified  = 1 THEN 'Yes' ELSE 'No' END       AS verified,
                CASE WHEN is_active    = 1 THEN 'Yes' ELSE 'No' END       AS active,
                CASE WHEN subscription_id IS NOT NULL THEN 'Yes' ELSE 'No' END  AS has_plan,
                CASE WHEN exhausted_free_trial = 1 THEN 'Yes' ELSE 'No' END AS trial_exhausted,
                created_at
            FROM users
            WHERE created_at >= %s AND created_at < %s
            ORDER BY created_at DESC
        """, (date_from, date_to))
        users = cur.fetchall()
        users = [{k: (str(v) if hasattr(v, 'isoformat') else v)
                  for k, v in row.items()} for row in users]

        # Total all-time
        cur.execute("SELECT COUNT(*) AS cnt FROM users")
        total_users = cur.fetchone()["cnt"]

        cur.close()
    finally:
        conn.close()

    return jsonify({
        "summary":     summary,
        "trend":       trend,
        "users":       users,
        "total_users": total_users,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5055, debug=False)