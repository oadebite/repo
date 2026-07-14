#!/usr/bin/env python3
"""
Daily Signup Report Script
Queries the signup database and sends a report via Brevo SMTP
with a CSV attachment to the marketing team.
"""

import os
import csv
import smtplib
import tempfile
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import mysql.connector

# ─────────────────────────────────────────────
# CONFIGURATION — update these values
# ─────────────────────────────────────────────
DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",
    "password": "",           # your MySQL root password
    "database": "signup",
}

BREVO_SMTP = {
    "host":     "smtp-relay.brevo.com",
    "port":     587,
    "user":     "your-brevo-login@email.com",   # your Brevo account email
    "password": "your-brevo-smtp-key",           # Brevo SMTP key (not account password)
}

EMAIL_FROM    = "reports@taxpadi.com"            # must be verified in Brevo
EMAIL_TO      = [
    "marketing@taxpadi.com",                     # add more recipients as needed
]
EMAIL_SUBJECT = "Daily Signup Report - {date}"
# ─────────────────────────────────────────────


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def fetch_summary(conn, date_from, date_to):
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT
            COUNT(*)                                   AS total_signups,
            SUM(is_verified = 1)                  AS verified_users,
            SUM(is_active   = 1)                  AS active_users,
            SUM(exhausted_free_trial = 1)         AS exhausted_trial,
            SUM(subscription_id IS NOT NULL)           AS has_subscription
        FROM users
        WHERE created_at >= %s AND created_at < %s
    """, (date_from, date_to))
    row = cursor.fetchone()
    cursor.close()
    return row


def fetch_daily_trend(conn, days=7):
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT
            DATE(created_at)           AS signup_date,
            COUNT(*)                   AS total,
            SUM(is_verified = 1)  AS verified,
            SUM(is_active   = 1)  AS active
        FROM users
        WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
        GROUP BY DATE(created_at)
        ORDER BY signup_date DESC
    """, (days,))
    rows = cursor.fetchall()
    cursor.close()
    return rows


def fetch_user_details(conn, date_from, date_to):
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT
            id,
            first_name,
            last_name,
            username                                                        AS email,
            phone_number,
            CASE WHEN is_verified  = 1 THEN 'Yes' ELSE 'No' END      AS verified,
            CASE WHEN is_active    = 1 THEN 'Yes' ELSE 'No' END      AS active,
            CASE WHEN subscription_id IS NOT NULL THEN 'Yes' ELSE 'No' END AS has_plan,
            CASE WHEN exhausted_free_trial = 1 THEN 'Yes' ELSE 'No' END AS trial_exhausted,
            created_at
        FROM users
        WHERE created_at >= %s AND created_at < %s
        ORDER BY created_at DESC
    """, (date_from, date_to))
    rows = cursor.fetchall()
    cursor.close()
    return rows


def fetch_total_users(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    count = cursor.fetchone()[0]
    cursor.close()
    return count


def build_csv(users, date_label):
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", delete=False, newline="", encoding="utf-8"
    )
    fieldnames = [
        "id", "first_name", "last_name", "email", "phone_number",
        "verified", "active", "has_plan", "trial_exhausted", "created_at"
    ]
    writer = csv.DictWriter(tmp, fieldnames=fieldnames)
    writer.writeheader()
    for u in users:
        writer.writerow({k: u.get(k, "") for k in fieldnames})
    tmp.close()
    return tmp.name


def build_html(summary, trend, date_label, total_users):
    trend_rows = ""
    for i, row in enumerate(trend):
        bg = "#f9fafb" if i % 2 == 0 else "#ffffff"
        trend_rows += f"""
        <tr style="background:{bg}">
            <td style="padding:10px;border-bottom:1px solid #e5e7eb">{row['signup_date']}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center"><b>{row['total']}</b></td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center">{row['verified']}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center">{row['active']}</td>
        </tr>"""

    return f"""
    <html><body style="font-family:Arial,sans-serif;color:#333;max-width:700px;margin:auto;padding:0">
    <div style="background:#1a56db;padding:24px 28px;border-radius:8px 8px 0 0">
        <h2 style="color:white;margin:0;font-size:20px">Daily Signup Report</h2>
        <p style="color:#c7d7ff;margin:6px 0 0;font-size:14px">{date_label}</p>
    </div>
    <div style="background:#f9fafb;padding:24px 28px;border:1px solid #e5e7eb;border-top:none">

        <h3 style="color:#1a56db;margin-top:0">Yesterday's Summary</h3>
        <table style="width:100%;border-collapse:collapse;margin-bottom:8px">
            <tr>
                <td style="background:#fff;border:1px solid #e5e7eb;padding:18px 12px;border-radius:6px;text-align:center">
                    <div style="font-size:32px;font-weight:bold;color:#1a56db">{summary['total_signups']}</div>
                    <div style="font-size:12px;color:#6b7280;margin-top:4px">New Signups</div>
                </td>
                <td style="width:12px"></td>
                <td style="background:#fff;border:1px solid #e5e7eb;padding:18px 12px;border-radius:6px;text-align:center">
                    <div style="font-size:32px;font-weight:bold;color:#059669">{summary['verified_users']}</div>
                    <div style="font-size:12px;color:#6b7280;margin-top:4px">Verified</div>
                </td>
                <td style="width:12px"></td>
                <td style="background:#fff;border:1px solid #e5e7eb;padding:18px 12px;border-radius:6px;text-align:center">
                    <div style="font-size:32px;font-weight:bold;color:#d97706">{summary['has_subscription']}</div>
                    <div style="font-size:12px;color:#6b7280;margin-top:4px">With Plan</div>
                </td>
                <td style="width:12px"></td>
                <td style="background:#fff;border:1px solid #e5e7eb;padding:18px 12px;border-radius:6px;text-align:center">
                    <div style="font-size:32px;font-weight:bold;color:#6366f1">{total_users}</div>
                    <div style="font-size:12px;color:#6b7280;margin-top:4px">Total Users</div>
                </td>
            </tr>
        </table>

        <h3 style="color:#1a56db;margin-top:28px">Last 7 Days Trend</h3>
        <table style="width:100%;border-collapse:collapse;background:#fff;border:1px solid #e5e7eb;border-radius:6px;overflow:hidden">
            <thead>
                <tr style="background:#1a56db;color:white">
                    <th style="padding:12px;text-align:left;font-weight:600">Date</th>
                    <th style="padding:12px;text-align:center;font-weight:600">Signups</th>
                    <th style="padding:12px;text-align:center;font-weight:600">Verified</th>
                    <th style="padding:12px;text-align:center;font-weight:600">Active</th>
                </tr>
            </thead>
            <tbody>{trend_rows}</tbody>
        </table>

        <div style="margin-top:24px;padding:14px;background:#eff6ff;border-left:4px solid #1a56db;border-radius:4px;font-size:13px;color:#374151">
            A CSV file with full user details for yesterday is attached.<br>
            This report is auto-generated daily at 7:00 AM WAT.
        </div>
    </div>
    <div style="background:#e5e7eb;padding:12px;text-align:center;font-size:11px;color:#9ca3af;border-radius:0 0 8px 8px">
        TaxPadi Automated Reporting System &mdash; Do not reply to this email
    </div>
    </body></html>
    """


def send_email(html_body, csv_path, date_label, total_new):
    msg = MIMEMultipart("mixed")
    msg["Subject"] = EMAIL_SUBJECT.format(date=date_label)
    msg["From"]    = EMAIL_FROM
    msg["To"]      = ", ".join(EMAIL_TO)

    msg.attach(MIMEText(html_body, "html"))

    with open(csv_path, "rb") as f:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f'attachment; filename="signups_{date_label}.csv"'
    )
    msg.attach(part)

    with smtplib.SMTP(BREVO_SMTP["host"], BREVO_SMTP["port"]) as server:
        server.ehlo()
        server.starttls()
        server.login(BREVO_SMTP["user"], BREVO_SMTP["password"])
        server.sendmail(EMAIL_FROM, EMAIL_TO, msg.as_string())

    print(f"Report sent | Date: {date_label} | New signups: {total_new}")


def main():
    today      = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday  = today - timedelta(days=1)
    date_label = yesterday.strftime("%Y-%m-%d")

    print(f"Generating signup report for {date_label}...")

    conn = get_db_connection()
    try:
        summary     = fetch_summary(conn, yesterday, today)
        trend       = fetch_daily_trend(conn, days=7)
        users       = fetch_user_details(conn, yesterday, today)
        total_users = fetch_total_users(conn)
    finally:
        conn.close()

    csv_path  = build_csv(users, date_label)
    html_body = build_html(summary, trend, date_label, total_users)

    try:
        send_email(html_body, csv_path, date_label, summary["total_signups"])
    finally:
        os.unlink(csv_path)


if __name__ == "__main__":
    main()