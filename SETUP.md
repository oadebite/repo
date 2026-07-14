# Signup Dashboard — Setup Guide

## Files
- `send_signup_report.py` — daily email script (cron)
- `api_server.py`         — Flask API backend for dashboard
- `dashboard.html`        — marketing team web dashboard
- `signup-dashboard.service` — systemd service
- `nginx-dashboard.conf`  — Nginx reverse proxy config

## Step 1 — Install dependencies

```bash
pip3 install flask mysql-connector-python --break-system-packages
```

## Step 2 — Deploy files to server

```bash
sudo mkdir -p /opt/signup-dashboard
sudo cp send_signup_report.py api_server.py dashboard.html /opt/signup-dashboard/
```

## Step 3 — Update credentials in both Python files

Edit `/opt/signup-dashboard/send_signup_report.py`:
- DB_CONFIG password
- BREVO_SMTP user + password
- EMAIL_FROM, EMAIL_TO

Edit `/opt/signup-dashboard/api_server.py`:
- DB_CONFIG password

## Step 4 — Test the email script manually

```bash
python3 /opt/signup-dashboard/send_signup_report.py
```

## Step 5 — Set up daily cron job (7 AM WAT = 6 AM UTC)

```bash
crontab -e
```

Add this line:
```
0 6 * * * /usr/bin/python3 /opt/signup-dashboard/send_signup_report.py >> /var/log/signup-report.log 2>&1
```

## Step 6 — Start the dashboard API as a service

```bash
sudo cp signup-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable signup-dashboard
sudo systemctl start signup-dashboard
sudo systemctl status signup-dashboard
```

## Step 7 — Set up Nginx

```bash
sudo cp nginx-dashboard.conf /etc/nginx/sites-available/signup-dashboard
sudo ln -s /etc/nginx/sites-available/signup-dashboard /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

## Step 8 — SSL (optional but recommended)

```bash
sudo certbot --nginx -d signup.taxpadi.com
```

## Access
- Dashboard: http://your-server-ip:5055 or https://signup.taxpadi.com
- Email: sent daily at 7 AM WAT automatically
