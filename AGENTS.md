# AGENTS.md

Repository memory for the Home Server Dashboard. Keep this file focused on
general setup, conventions, and invariants that apply across tasks.

## Project overview

- Self-hosted home-server control panel for a Raspberry Pi.
- Backend: FastAPI + Uvicorn, SQLite, Pydantic settings.
- Frontend: plain HTML/CSS/JavaScript PWA with no build step.
- Persistence: SQLite database, uploaded icons, and a generated session secret
  under `DATA_DIR`.
- Deployment: Docker Compose or `start.sh`; default port `8000`.

## Repository layout

```text
backend/
  main.py           FastAPI app, routes, lifespan monitor loop, command execution
  config.py         Pydantic settings loaded from .env; DATA_DIR and DB_PATH
  database.py       SQLite connection helper, schema creation, light migrations
  models.py         Pydantic request payloads and validators
  auth.py           Session cookies, CSRF, login rate limiting, bcrypt hashes
  health.py         HTTP/TCP health checks and status cache
  history.py        Uptime history storage and summaries
  metrics.py        System CPU/RAM/swap/disk/temperature history and chart series
  alerts.py         Telegram/webhook alerts and alert settings
  ssrf.py           Health-target allowlist and private-address protections
  serverinfo.py     CPU/RAM/swap/disk/temperature/USB host metrics
  seed.py           First-run admin and default application seeding
  command_safety.py Rejects commands that start with sudo
frontend/
  index.html/app.js  Public dashboard
  admin.html/admin.js Admin panel
  style.css           Shared styles
  sw.js               Service worker and cache version
data/                 Persisted SQLite DB, icons, session secret
Docs/                 Host setup notes (home_server_master.md)
```

## Common commands

### Docker

```bash
cp .env.example .env
# Set a strong ADMIN_PASSWORD in .env before starting.
docker compose up -d --build
# Dashboard: http://SERVER_IP:8000
# Admin:     http://SERVER_IP:8000/admin
```

### Local

```bash
python3 -m pip install --break-system-packages -r backend/requirements.txt
cp .env.example .env
# Set ADMIN_PASSWORD.
chmod +x start.sh
./start.sh
```

`start.sh` refuses to start if `ADMIN_PASSWORD` is missing or still set to
`change-this-password`.

### Direct Uvicorn (useful for preview/testing)

```bash
PYTHONPATH="$PWD" python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Set `DATA_DIR` to a temporary directory when testing so the repository `data/`
directory is not modified:

```bash
DATA_DIR=/tmp/dashboard-test ADMIN_PASSWORD=testpass \
  python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### Verification

There is currently no automated test suite, lint config, or `package.json`.
Use these checks after changes:

```bash
python -m py_compile backend/*.py
node --check frontend/app.js
node --check frontend/admin.js
```

For backend behavior, a FastAPI `TestClient` script can exercise real routes
against a temporary `DATA_DIR`. Health: `GET /api/health`.

## Configuration

Settings live in `backend/config.py` and are loaded from `.env`
(`.env.example` documents the available variables). Important values:

- `ADMIN_USERNAME` / `ADMIN_PASSWORD` - first-run admin account.
- `RESET_ADMIN_PASSWORD` - replace the stored hash once, then set back to false.
- `DATA_DIR` - SQLite DB, icons, and session secret location.
- `SESSION_DAYS`, `COOKIE_SECURE`, `TRUST_PROXY` - session/cookie behavior.
- `ALLOWED_HEALTHCHECK_HOSTS` - comma-separated health-check allowlist.
- `HEALTH_INTERVAL_SECONDS` - monitor interval (clamped to 30-60s).
- `FILEBROWSER_URL`, `FREELLMAPI_URL`, `TELEGRAM_BOT_URL`,
  `PERSONAL_WEBSITE_URL` - default seeded entries.

## Code conventions

- Backend code uses 4-space indent, type hints, and small helper functions.
- Keep route handlers in `backend/main.py`; request models in `models.py`.
- Add SQLite schema changes to `init_db()` with `CREATE TABLE IF NOT EXISTS`
  and `ALTER TABLE` guards for existing installs.
- Use `db_session()` for transactions; it commits on success and rolls back on
  exceptions.
- Admin mutating routes must use `Depends(require_admin)`. The frontend must
  send `X-CSRF-Token` matching the `dashboard_csrf` cookie.
- Validate health-check targets through `backend/ssrf.py`; never bypass the
  allowlist.
- Frontend is plain JavaScript. Escape rendered data with `escapeHtml`.
- When changing CSS/JS, bump the `?v=N` query string in `index.html` /
  `admin.html` and the `CACHE_NAME`/`PRECACHE` versions in `sw.js`.
- Do not introduce a frontend build step or external CDN dependency.

## Security invariants

- Admin access is effectively host-level access: Docker Compose runs the
  dashboard privileged with `pid: host`, and command execution can use
  `nsenter` to run in host namespaces.
- Keep session cookies, CSRF, login rate limiting, and health-target SSRF
  protections intact.
- Saved run commands are executed by database id, not arbitrary request text.
  `command_safety.ensure_command_allowed()` rejects `sudo` at save time and
  again at execution time.
- Do not log or commit secrets from `.env`, `data/.session_secret`, or the
  SQLite database.
- Dashboard visitors authenticate separately from admins. `users` rows store a
  normalized lowercase email, username, and a bcrypt `pin_hash`. Sessions use
  the `dashboard_user_session` cookie and only grant dashboard read access;
  admin routes still require `dashboard_session` plus CSRF. Dashboard data
  routes accept either a dashboard user session or an admin session.

## Persistence and operations

- `DATA_DIR/dashboard.db` is the main database; it uses WAL and foreign keys.
- `users` holds dashboard visitors (`email`, `username`, `pin_hash`). Admin
  accounts stay in `admin_users`; the two auth systems are intentionally
  separate. The admin panel's Users section manages `users` through
  `/api/admin/users`.
- `health_history` keeps probe results for 7 days. `system_metrics` keeps
  CPU/RAM/disk/temperature samples for 7 days; the monitor loop records one
  sample per interval and the dashboard chart downsamples to 96 points.
- `POST /api/admin/database/analyze` returns a `health_history` summary with
  `total_rows`, normalized `status_counts` (`online`/`offline`/`unknown`),
  `latency_ms` (`avg`/`min`/`max`), `date_min`/`date_max`, `available_dates`
  and `by_date` buckets. Dates use the analyzed database's stored
  `settings.timezone`, falling back to `ALERT_TIMEZONE`. The admin panel
  renders this as a review card and filters by date client-side, so the
  dropdown never re-uploads or re-analyzes the backup.
- `DATA_DIR/freellm_usage.json` is refreshed by a host cron every 5 minutes and
  powers the dashboard FreeLLMAPI Usage card (`freellm_usage` in
  `/api/dashboard`, plus `/api/freellm-usage`). Missing or invalid JSON yields
  `{"available": false}`; the card then shows as unavailable.
- `DATA_DIR/instabox_status.json` is refreshed by a host cron on `rasp2` and
  powers the dashboard InstaBox (rasp2) Status section (`instabox` in
  `/api/dashboard`, plus `/api/instabox-status`). It reports `cpu_percent`,
  `memory`, `disk_root`, and `disk_data` usage. Missing or invalid JSON yields
  `{"available": false}` and the cards show as unavailable. The section's fifth
  card is the FreeLLMAPI probe (`freellmapi` in `/api/dashboard`, plus
  `/api/freellmapi-status`), which uses `settings.freellmapi_probe_url` through
  `validate_health_target` / `check_http` like the Nextcloud probe. The rasp2
  refresh endpoint re-runs that probe and returns it alongside `status`.
- `POST /api/admin/instabox/{target}/refresh` lets an admin pull fresh metrics on
  demand. `target` must be `rasp2` or `rasp2nc` (otherwise HTTP 400); it maps to a
  fixed script path, runs `nsenter -t 1 -m -u -i -n su - pi -c <script>` with a 15s
  timeout, re-reads the JSON, and returns `{"ok": true, "target", "status"}`.
  Failures return 502 with the captured `stderr` (then `stdout`) text from the
  script as `message`, normalized to one line and truncated to 400 characters,
  so the dashboard shows the real host/SSH error text inline; timeouts return
  504 with the same captured output when available. A 10-minute cooldown per
  target is recorded in `settings` (`instabox_refresh_last_<target>`); a repeat
  request is skipped and returns HTTP 429 with `{"message",
  "retry_after_seconds"}`, which the dashboard renders as an amber warning.
  Failed refreshes do not start a cooldown. The dashboard shows the button only
  for admins and never triggers a refresh on page load.
- `DATA_DIR/instabox_rasp2nc_status.json` is refreshed by `/home/pi/rasp2nc.sh`
  every 5 minutes on `rasp` and powers the dashboard InstaBox (rasp2nc) Status
  section (`instabox_rasp2nc` in `/api/dashboard`, plus
  `/api/instabox-rasp2nc-status`). It shares the same schema as
  `instabox_status.json` and additionally feeds the Nextcloud health card.
- `GET /api/nextcloud-status` probes `settings.nextcloud_url` (default
  `https://instabox-rasp2nc.tail2286f0.ts.net/status.php`) through
  `validate_health_target` / `check_http` with SSRF allowlist, reporting
  online/offline and latency. When validation fails (unresolvable host, private
  resolved address, empty URL) the endpoint returns `{"available": false}` with
  a `message`, and the dashboard card shows that message under `Unknown`.
- `DATA_DIR/icons/` stores uploaded application icons.
- `DATA_DIR/.session_secret` stores the generated session signing secret.
- `BACKUP_DIR` stores server-side `dashboard-*.db.gz` snapshots from
  Admin > Database Maintenance. It defaults to `DATA_DIR/backups`; Docker
  Compose sets `/backups` and mounts host `./backups` there. Backups use
  SQLite's online backup API; restore requires the current admin password,
  validates the SQLite header and `PRAGMA integrity_check`, then keeps a
  pre-restore safety backup before replacing the live database.
- In Docker, `./data` is mounted at `/app/data` and `./backups` at `/backups`.
- Back up the database and icons before upgrades:

```bash
docker compose stop
cp data/dashboard.db backups/dashboard-$(date +%F).db
cp -r data/icons backups/icons-$(date +%F)
docker compose start
```

## Documentation

- `README.md` - feature overview, API list, deployment, and security notes.
- `home_server_dashboard_readme.md` - duplicated readme.
- `Docs/home_server_master.md` - Raspberry Pi host setup guide.

## Notes / limitations

- The Power Delivery card reads `vcgencmd get_throttled` for under-voltage and
  throttle flags. When the board exposes it, `vcgencmd pmic_read_adc` supplies
  the 5V input rail (`EXT5V_V`); the card flags below 4.75 V as low and above
  5.25 V as high. Older Pis without that ADC still show firmware under-voltage
  alerts. The first warning of the current episode is stored in the `settings`
  table under `power_last_warning` (episode state in `power_warning_active`) and
  shown as a simple date/time next to the status.
- This memory was written after exploring the repository at a high level;
  it may not cover every module or deployment detail.
- No automated tests, lint, or typecheck are configured. If those are added,
  document their commands here.
