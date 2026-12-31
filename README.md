# Home Server Dashboard

A lightweight, self-hosted control panel for a personal home server. It provides a dark-mode welcome page, live application health checks through a backend API, and a session-protected admin panel for managing services.

## Features

- Responsive dashboard for File Browser, FreeLLMAPI, Telegram Bot, personal websites, and extra apps you add
- Connectivity section for USB drives, Bluetooth, Wireless LAN, and Tailscale with power toggles, connected devices/peers, and last activity. Turning Tailscale off requires the admin password.
- Bluetooth power toggle also sets the adapter discoverable and pairable
- Backend health checks over HTTP, HTTPS, or TCP (avoids browser CORS limits)
- 24h/7d uptime history, latency bars, and sparklines from stored probe results
- 24h trend sparklines on the CPU, RAM, swap, disk, and temperature cards
- Power Delivery card with a visible warning sign when the 5V input voltage is low or high, plus Raspberry Pi under-voltage/throttle flags
- 7-day health-check activity chart in Admin > Database Maintenance
- Telegram or HTTPS webhook alerts after consecutive failures, with optional quiet hours
- Installable PWA with cached CSS/JS for faster repeat visits
- SQLite persistence for applications, dashboard users, and the hashed admin account
- Email and PIN login gate for dashboard visitors, with a Users section in `/admin`
- Session cookies, CSRF protection, login rate limiting, and health-check host allowlisting
- Docker Compose deployment with a persistent data volume

## Project layout

```text
home-server-dashboard/
├── backend/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── auth.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── admin.html
│   ├── style.css
│   └── app.js
├── data/
│   └── dashboard.db
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Quick start with Docker

1. Copy the environment template:

```bash
cp .env.example .env
```

2. Set a strong admin password and your service URLs in `.env`. Keep `DASHBOARD_NAME=Saladimu Server`.

3. Start the stack:

```bash
docker compose up -d --build
```

4. Open `http://SERVER_IP:8000`.

5. Sign in at `/admin` with `ADMIN_USERNAME` and `ADMIN_PASSWORD`.

The first start creates the admin user from `ADMIN_PASSWORD` and seeds the three example applications. After that, the hashed password in SQLite is used. Set `RESET_ADMIN_PASSWORD=true` only when you intentionally want to replace the stored hash, then set it back to `false`.

## Local start without Docker

```bash
python3 -m pip install --break-system-packages -r backend/requirements.txt
cp .env.example .env
```

Edit `.env`, then:

```bash
chmod +x start.sh
./start.sh
```

The dashboard listens on port 8000.

## Initial admin setup

- Username comes from `ADMIN_USERNAME` (default `admin`).
- Password comes from `ADMIN_PASSWORD` and is hashed with bcrypt before storage.
- Never put the password in frontend files.
- After the first successful boot, keep `RESET_ADMIN_PASSWORD=false`.

If login is locked after failed attempts, wait 15 minutes or sign in from a new source address.

## Example application configuration

These defaults are seeded on first launch from `.env`:

| Application | Example URL | Health check |
|---|---|---|
| File Browser | `http://127.0.0.1:8081` | HTTP GET on the same URL |
| FreeLLMAPI | `http://127.0.0.1:8082` | HTTP GET on the same URL |
| Telegram Bot | `http://127.0.0.1:8083` | HTTP GET on the same URL |
| Personal Website | `https://saladimu.my.id` | HTTPS GET on the public site |

If a service exposes `/health`, set that as the health-check URL in the admin panel. For apps without HTTP, use method `tcp` plus host and port.

When the dashboard runs in Docker and the apps run on the host, use a reachable hostname such as `host.docker.internal` or the LAN IP, then add that host to `ALLOWED_HEALTHCHECK_HOSTS`.

## Health checks and SSRF protection

The browser never probes application URLs directly. The backend checks them every 30-60 seconds.

Health-check targets must:

- Use `http`, `https`, or `tcp`
- Belong to `ALLOWED_HEALTHCHECK_HOSTS`, extra hosts added in Admin > Allowed Health-check Hosts, or a matching wildcard such as `*.saladimu.my.id`
- Avoid credentials in URLs
- Avoid metadata hostnames

Private or loopback addresses are allowed only when the hostname or IP is present in the allowlist. This is intentional for a home server, but keep the allowlist limited to services you control.

## Public and dashboard APIs

Public:

- `GET /api/health`

Dashboard (dashboard user session or admin session required):

- `GET /api/dashboard`
- `GET /api/apps`
- `GET /api/status`
- `GET /api/status?refresh=true`
- `GET /api/websites`
- `GET /api/websites/status`
- `GET /api/server-info`
- `GET /api/metrics/history?hours=24`
- `GET /api/freellm-usage`
- `GET /api/instabox-status`
- `GET /api/user/session`
- `POST /api/user/login`
- `POST /api/user/logout`

Admin (session cookie required):

- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/session`
- `GET /api/admin/users`
- `POST /api/admin/users`
- `PUT /api/admin/users/{id}`
- `DELETE /api/admin/users/{id}`
- `GET /api/admin/apps`
- `POST /api/admin/apps`
- `PUT /api/admin/apps/{id}`
- `PUT /api/admin/apps/{id}/visibility`
- `POST /api/admin/apps/{id}/run`
- `GET /api/admin/run-commands`
- `POST /api/admin/run-commands`
- `PUT /api/admin/run-commands/{id}`
- `DELETE /api/admin/run-commands/{id}`
- `DELETE /api/admin/apps/{id}`
- `GET /api/admin/websites`
- `POST /api/admin/websites`
- `PUT /api/admin/websites/{id}`
- `PUT /api/admin/websites/{id}/visibility`
- `DELETE /api/admin/websites/{id}`
- `PUT /api/admin/reorder`
- `GET /api/admin/alerts`
- `PUT /api/admin/alerts`
- `POST /api/admin/alerts/test`
- `GET /api/admin/healthcheck-hosts`
- `POST /api/admin/healthcheck-hosts`
- `PUT /api/admin/healthcheck-hosts`
- `DELETE /api/admin/healthcheck-hosts?host=`
- `POST /api/admin/instabox/{target}/refresh` — runs the host refresh script for
  `rasp2` or `rasp2nc` and returns the refreshed card metrics. Refreshes are
  rate limited per target: a repeat within 10 minutes is skipped and returns
  HTTP 429 with `retry_after_seconds`.
- `GET /api/admin/health-history/stats` — DB size, health history count, backup directory, stored backups
- `POST /api/admin/health-history/purge` — `{"mode":"older_than_days","days":7,"vacuum":true}` or `{"mode":"all","vacuum":false}`
- `POST /api/admin/database/backup?save=true` — download a consistent `dashboard-*.db.gz`; `save=true` also keeps a copy in `BACKUP_DIR`
- `POST /api/admin/database/restore` — multipart `file` (`.gz`) or `filename` of a stored server backup, plus the current admin `password`
- `POST /api/admin/database/analyze` — multipart `file` (`.db.gz`, `.sql.gz`, `.tar.gz`, `.db`, `.sql`) or `filename` plus optional `directory`; returns read-only integrity, table/row, and `health_history` statistics without touching the live database
- `POST /api/usb/mount`
- `POST /api/usb/unmount`
- `POST /api/bluetooth/power`
- `POST /api/wifi/power`
- `POST /api/admin/wifi/rescan`
- `POST /api/admin/wifi/connect`
- `POST /api/admin/tailscale/toggle` — accepts `{"state":"on"}` or `{"state":"off","password":"..."}`. Turning Tailscale off requires the logged-in admin password.
- `POST /api/admin/icons`

Mutating admin requests must send header `X-CSRF-Token` matching the `dashboard_csrf` cookie.

## Server metrics

CPU, RAM, swap, disk, and uptime are read from the dashboard host with `psutil`. Temperature prefers `vcgencmd measure_temp pmic` (then `vcgencmd measure_temp`), and falls back to `/sys/class/thermal` so it still works inside Docker. If a metric cannot be collected, the UI shows `Not Available`. Values are never invented.

Docker Compose runs the dashboard `privileged` with `pid: host` so `vcgencmd` can reach the Pi firmware. Rebuild after pulling: `docker compose up -d --build`.

A background loop stores a lightweight CPU/RAM/swap/disk/temperature sample every interval in `system_metrics`. Samples are kept for 7 days and downsample to at most 96 points for the 24h sparklines on the CPU, RAM, swap, disk, and temperature cards.

## Uptime history

Each probe result is stored for 7 days. The dashboard shows a 24h sparkline, 24h uptime percent, and average latency when enough checks exist. Admin > Database Maintenance also shows a 7-day stacked chart of online, offline, and unknown checks. History is not fabricated; new installs show `Uptime N/A` until checks accumulate.

## Down alerts

Configure alerts in Admin > Down Alerts, or with environment variables:

- Telegram: create a bot with BotFather, start a chat, then set `ALERT_TELEGRAM_BOT_TOKEN` and `ALERT_TELEGRAM_CHAT_ID`
- Webhook: HTTPS URL only, same public-host rules as website health checks
- `ALERT_FAIL_THRESHOLD` consecutive offline checks before a down alert (default 2)
- Quiet hours use `ALERT_QUIET_START` / `ALERT_QUIET_END` as `HH:MM` in `ALERT_TIMEZONE`
- Alert messages show the check time in `ALERT_TIMEZONE`

A recovery message is sent when a previously down service comes back online. Use Send Test after saving.

## Backup and update

Admin > Database Maintenance can download a consistent gzip snapshot of
`dashboard.db` (`.db.gz`) and restore one by upload or from a stored server
copy. Restoring requires the current admin password, runs an SQLite integrity
check, and creates a safety backup before replacing the live database.

The same section can analyze a backup without restoring it. Analyze accepts
stored files or uploads ending in `.db.gz`, `.sql.gz`, `.tar.gz`, `.db`, or
`.sql`. SQLite files are opened read-only for an integrity check, table row
counts, and `health_history` statistics (row count, date span, status counts,
and latency min/average/max). `tar.gz` members are listed safely and contained
databases or SQL dumps are inspected without extracting to the live data
directory. SQL dumps are streamed to count statements and inserts; they are
never executed.

Server-side backups are stored in `BACKUP_DIR`. Local runs default to
`DATA_DIR/backups`. Docker Compose sets `BACKUP_DIR=/backups` and mounts host
`./backups` (i.e. `/home/pi/homeserver/backups`) into the container, so backups
survive container rebuilds. Set `BACKUP_DIR=/app/data/backups` in `.env` to
keep them inside the existing data mount instead.

You can also back up the SQLite database and uploaded icons manually:

```bash
docker compose stop
cp data/dashboard.db backups/dashboard-$(date +%F).db
cp -r data/icons backups/icons-$(date +%F)
docker compose start
```

Update:

```bash
git pull
docker compose up -d --build
```

The `./data` directory is mounted as a volume, so applications and the admin account survive rebuilds.

## Security recommendations

- Change `ADMIN_PASSWORD` before the first start.
- Do not expose port 8000 to the public internet. Put it behind a reverse proxy, VPN, or LAN-only bind.
- Set `COOKIE_SECURE=true` when serving HTTPS.
- Set `TRUST_PROXY=true` only behind a trusted reverse proxy.
- Keep `ALLOWED_HEALTHCHECK_HOSTS` as small as possible.
- Review health-check URLs before saving them. The backend rejects targets outside the allowlist.
- The Applications panel runs commands saved in Admin > Parameter Run Command as the dashboard user. Commands that start with `sudo` are rejected. Keep admin credentials private and do not expose the dashboard publicly without a trusted access layer.
- Rotate the admin password with `RESET_ADMIN_PASSWORD=true`, restart once, then set it back to `false`.
- Dashboard users authenticate with an email and a 4-8 digit PIN. Manage them in Admin > Users; PINs are stored as bcrypt hashes. Deleting a user invalidates their dashboard session on the next request.

## Environment variables

| Variable | Purpose |
|---|---|
| `ADMIN_USERNAME` | Initial admin username |
| `ADMIN_PASSWORD` | Initial admin password, used only on first setup or reset |
| `RESET_ADMIN_PASSWORD` | Replace the stored password hash on startup |
| `SERVER_HOSTNAME` | Hostname shown on the dashboard |
| `ALLOWED_HEALTHCHECK_HOSTS` | Comma-separated hosts permitted for probes |
| `FILEBROWSER_URL` | Seed URL for File Browser |
| `FREELLMAPI_URL` | Seed URL for FreeLLMAPI |
| `TELEGRAM_BOT_URL` | Seed URL for Telegram Bot |
| `PERSONAL_WEBSITE_URL` | Seed URL for the Personal Website section |
| `HEALTH_INTERVAL_SECONDS` | Probe interval, clamped to 30-60 seconds |
| `COOKIE_SECURE` | Set true when using HTTPS |
| `ALERT_ENABLED` | Enable down alerts |
| `ALERT_TELEGRAM_BOT_TOKEN` | Telegram bot token |
| `ALERT_TELEGRAM_CHAT_ID` | Telegram chat ID |
| `ALERT_WEBHOOK_URL` | HTTPS webhook for down/recovery events |
| `ALERT_FAIL_THRESHOLD` | Consecutive failures before alerting |
| `ALERT_QUIET_START` | Quiet-hours start, `HH:MM` |
| `ALERT_QUIET_END` | Quiet-hours end, `HH:MM` |
| `ALERT_TIMEZONE` | IANA timezone for quiet hours |
| `DATA_DIR` | SQLite and icon storage directory |
| `BACKUP_DIR` | Server-side DB backup directory; defaults to `DATA_DIR/backups`, Docker Compose uses `/backups` |
