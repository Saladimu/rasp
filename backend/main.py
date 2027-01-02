import asyncio
import json
import logging
import math
import os
import re
import secrets
import subprocess
from urllib.parse import urlparse
import sqlite3
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from starlette.middleware.gzip import GZipMiddleware

from .auth import (
    CSRF_COOKIE_NAME,
    clear_dashboard_user_cookie,
    clear_session_cookies,
    client_ip,
    current_dashboard_user,
    current_user,
    hash_password,
    record_attempt,
    require_admin,
    require_dashboard_access,
    set_dashboard_user_cookie,
    set_session_cookies,
    too_many_attempts,
    verify_admin_password,
    verify_password,
)
from .config import DATA_DIR, settings
from .database import (
    ANALYSIS_SUFFIXES,
    MAX_BACKUP_UPLOAD_BYTES,
    BackupAnalysisError,
    DatabaseBusyError,
    RestoreError,
    analyze_backup_file,
    create_database_backup,
    db_session,
    health_history_stats,
    init_db,
    purge_health_history,
    resolve_analysis_filename,
    resolve_backup_filename,
    restore_database_from_gzip,
    row_to_dict,
)
from .alerts import (
    load_alert_settings,
    process_alerts,
    public_alert_settings,
    save_alert_settings,
    send_reminder,
    send_test_alert,
)
from .command_safety import CommandNotAllowed, ensure_command_allowed
from .health import cache_for, check_apps, check_http, close_http_client, empty_status
from .history import delete_history, overall_uptime, summaries_for
from .metrics import metrics_series, record_metrics
from .models import (
    TELEGRAM_CHAT_ID_RE,
    AlertSettingsPayload,
    AppPayload,
    BluetoothPowerPayload,
    DashboardUserLoginRequest,
    DashboardUserPayload,
    HostPayload,
    HealthHistoryPurgePayload,
    LoginRequest,
    ReminderPayload,
    ReminderTogglePayload,
    ReorderPayload,
    RunCommandEntryPayload,
    RunCommandPayload,
    TailscaleTogglePayload,
    TelegramRecipientPayload,
    UnmountPayload,
    VisibilityPayload,
    WiFiConnectPayload,
    WiFiPowerPayload,
)
from .seed import bootstrap
from .serverinfo import collect_resource_metrics, collect_server_info
from .ssrf import (
    HealthCheckTargetError,
    add_extra_host,
    allowed_healthcheck_hosts,
    extra_hosts_payload,
    remove_extra_host,
    rename_extra_host,
    validate_app_url,
    validate_health_target,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
ICON_DIR = DATA_DIR / "icons"
FREELLM_USAGE_PATH = DATA_DIR / "freellm_usage.json"
INSTABOX_STATUS_PATH = DATA_DIR / "instabox_status.json"
INSTABOX_RASP2NC_STATUS_PATH = DATA_DIR / "instabox_rasp2nc_status.json"
INSTABOX_REFRESH_SCRIPTS = {
    "rasp2": "/home/pi/update_instabox_status.sh",
    "rasp2nc": "/home/pi/rasp2nc.sh",
}
INSTABOX_STATUS_PATHS = {
    "rasp2": INSTABOX_STATUS_PATH,
    "rasp2nc": INSTABOX_RASP2NC_STATUS_PATH,
}
INSTABOX_REFRESH_TIMEOUT_SECONDS = 15
INSTABOX_REFRESH_COOLDOWN_SECONDS = 600
SAFE_FILENAME = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
COMMAND_TIMEOUT_SECONDS = 60
COMMAND_OUTPUT_LIMIT = 8000
WIFI_INTERFACE = "wlan0"
WIFI_ACTIVATION_TIMEOUT_SECONDS = 20
TELEGRAM_LOG_COMMAND = (
    'journalctl -u telegram-bot -n 20 --no-pager | grep "Incoming chat_id="'
)
TELEGRAM_LOG_TIMEOUT_SECONDS = 15
TELEGRAM_LOGGED_CHAT_ID_RE = re.compile(r"chat_id=(-?\d+)")
TELEGRAM_LOGGED_USERNAME_RE = re.compile(r"(?:username|user)=@?([A-Za-z0-9_]+)")
TELEGRAM_LOG_TIMESTAMP_RE = re.compile(r"^([A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})")
WIFI_SCAN_TIMEOUT_SECONDS = 30
REMINDER_LOOP_SECONDS = 20
_reminder_recipient_warnings: dict[int, str] = {}

logger = logging.getLogger(__name__)


def public_app(row: dict[str, Any]) -> dict[str, Any]:
    kind = row.get("kind") or "application"
    status_info = cache_for(kind).get(row["id"], {})
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "url": row["url"],
        "icon": row["icon"],
        "kind": kind,
        "monitoring_enabled": bool(row["monitoring_enabled"]),
        "visible": bool(row.get("visible", 1)),
        "display_order": row["display_order"],
        "status": status_info.get("status", "unknown"),
        "latency_ms": status_info.get("latency_ms"),
        "last_checked": status_info.get("last_checked"),
        "last_success": status_info.get("last_success"),
    }


def admin_app(row: dict[str, Any]) -> dict[str, Any]:
    payload = public_app(row)
    payload.update(
        {
            "health_url": row["health_url"],
            "health_method": row["health_method"],
            "health_port": row["health_port"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
    )
    return payload


def fetch_apps(kind: str | None = None, visible_only: bool = False) -> list[dict[str, Any]]:
    query = "SELECT * FROM apps"
    clauses = []
    params: list[Any] = []
    if kind:
        clauses.append("kind = ?")
        params.append(kind)
    if visible_only:
        clauses.append("visible = 1")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY display_order ASC, id ASC"
    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def fetch_dashboard_users() -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, email, username, note, description, created_at, updated_at
            FROM users
            ORDER BY username COLLATE NOCASE, id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_dashboard_user_row(conn, user_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT id, email, username, note, description, created_at, updated_at
        FROM users
        WHERE id = ?
        """,
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def validate_payload(payload: AppPayload) -> None:
    try:
        validate_app_url(payload.url)
        if payload.monitoring_enabled:
            target = payload.health_url or payload.url
            allowed = allowed_healthcheck_hosts()
            validate_health_target(
                target,
                payload.health_method,
                payload.health_port,
                allowed,
                allow_public=(payload.kind == "website"),
            )
    except HealthCheckTargetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def place_display_order(conn, kind: str, desired: int, exclude_id: int | None = None) -> tuple[int, bool]:
    query = "SELECT id, display_order FROM apps WHERE kind = ?"
    params: list[Any] = [kind]
    if exclude_id is not None:
        query += " AND id != ?"
        params.append(exclude_id)
    rows = conn.execute(query, params).fetchall()
    orders = [int(row["display_order"] or 0) for row in rows]
    if desired <= 0:
        return (max(orders) + 1 if orders else 1), False
    if desired in orders:
        shift_sql = "UPDATE apps SET display_order = display_order + 1, updated_at = datetime('now') WHERE kind = ? AND display_order >= ?"
        shift_params: list[Any] = [kind, desired]
        if exclude_id is not None:
            shift_sql += " AND id != ?"
            shift_params.append(exclude_id)
        conn.execute(shift_sql, shift_params)
        return desired, True
    return desired, False


def insert_entry(payload: AppPayload) -> dict[str, Any]:
    with db_session() as conn:
        display_order, shifted = place_display_order(conn, payload.kind, payload.display_order)
        cursor = conn.execute(
            """
            INSERT INTO apps (
                name, description, url, icon, health_url, health_method,
                health_port, monitoring_enabled, display_order, kind, visible
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.description,
                payload.url,
                payload.icon,
                payload.health_url or payload.url,
                payload.health_method,
                payload.health_port,
                1 if payload.monitoring_enabled else 0,
                display_order,
                payload.kind,
                1 if payload.visible else 0,
            ),
        )
        app_id = cursor.lastrowid
        row = dict(conn.execute("SELECT * FROM apps WHERE id = ?", (app_id,)).fetchone())
    result = admin_app(row)
    result["order_shifted"] = shifted
    return result


def update_entry(app_id: int, payload: AppPayload) -> dict[str, Any]:
    with db_session() as conn:
        existing = conn.execute("SELECT id, kind, display_order FROM apps WHERE id = ?", (app_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Entry not found.")
        if existing["kind"] != payload.kind:
            raise HTTPException(status_code=400, detail="Cannot change entry type.")
        display_order, shifted = place_display_order(conn, payload.kind, payload.display_order, app_id)
        conn.execute(
            """
            UPDATE apps SET
                name = ?, description = ?, url = ?, icon = ?, health_url = ?,
                health_method = ?, health_port = ?, monitoring_enabled = ?,
                display_order = ?, visible = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                payload.name,
                payload.description,
                payload.url,
                payload.icon,
                payload.health_url or payload.url,
                payload.health_method,
                payload.health_port,
                1 if payload.monitoring_enabled else 0,
                display_order,
                1 if payload.visible else 0,
                app_id,
            ),
        )
        row = dict(conn.execute("SELECT * FROM apps WHERE id = ?", (app_id,)).fetchone())
    cache_for(payload.kind).pop(app_id, None)
    result = admin_app(row)
    result["order_shifted"] = shifted
    return result


def delete_entry(app_id: int, kind: str) -> None:
    with db_session() as conn:
        existing = conn.execute("SELECT id, kind FROM apps WHERE id = ?", (app_id,)).fetchone()
        if not existing or existing["kind"] != kind:
            raise HTTPException(status_code=404, detail="Entry not found.")
        conn.execute("DELETE FROM apps WHERE id = ?", (app_id,))
    cache_for(kind).pop(app_id, None)
    delete_history(app_id)


def fetch_run_commands() -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM run_commands ORDER BY name COLLATE NOCASE ASC, id ASC"
        ).fetchall()
    return [dict(row) for row in rows]


def insert_run_command(payload: RunCommandEntryPayload) -> dict[str, Any]:
    try:
        with db_session() as conn:
            cursor = conn.execute(
                "INSERT INTO run_commands (name, command) VALUES (?, ?)",
                (payload.name, payload.command),
            )
            row = conn.execute(
                "SELECT * FROM run_commands WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=400, detail="A command with this name already exists.") from exc
    return dict(row)


def update_run_command(command_id: int, payload: RunCommandEntryPayload) -> dict[str, Any]:
    try:
        with db_session() as conn:
            existing = conn.execute(
                "SELECT id FROM run_commands WHERE id = ?", (command_id,)
            ).fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Run command not found.")
            conn.execute(
                """
                UPDATE run_commands
                SET name = ?, command = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (payload.name, payload.command, command_id),
            )
            row = conn.execute(
                "SELECT * FROM run_commands WHERE id = ?", (command_id,)
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=400, detail="A command with this name already exists.") from exc
    return dict(row)


def delete_run_command(command_id: int) -> None:
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM run_commands WHERE id = ?", (command_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Run command not found.")


def _reminder_timezone(cfg: dict[str, Any] | None = None) -> ZoneInfo:
    try:
        cfg = cfg or load_alert_settings()
        name = (cfg.get("timezone") or settings.alert_timezone or "Asia/Jakarta").strip()
        return ZoneInfo(name)
    except Exception:
        try:
            return ZoneInfo("Asia/Jakarta")
        except Exception:
            return timezone.utc


def _parse_reminder_moment(target_date: str, target_time: str) -> datetime | None:
    try:
        return datetime.strptime(f"{target_date} {target_time}", "%d-%m-%y %H:%M")
    except (TypeError, ValueError):
        return None


def _next_recurring_date(moment: datetime, now_local: datetime) -> str:
    next_moment = moment + timedelta(days=1)
    while next_moment <= now_local:
        next_moment += timedelta(days=1)
    return next_moment.strftime("%d-%m-%y")


def public_reminder(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "message": row["message"],
        "target_date": row["target_date"],
        "target_time": row["target_time"],
        "recipient": row.get("recipient") or "",
        "recurring": bool(row["recurring"]),
        "active": bool(row["active"]),
        "last_sent_slot": row.get("last_sent_slot"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def fetch_reminders(active_only: bool = False) -> list[dict[str, Any]]:
    query = "SELECT * FROM reminders"
    if active_only:
        query += " WHERE active = 1"
    with db_session() as conn:
        rows = conn.execute(query).fetchall()
    items = [dict(row) for row in rows]
    items.sort(
        key=lambda item: (
            0 if item["active"] else 1,
            _parse_reminder_moment(item["target_date"], item["target_time"]) or datetime.max,
            item["id"],
        )
    )
    return [public_reminder(item) for item in items]


def insert_reminder(payload: ReminderPayload) -> dict[str, Any]:
    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO reminders (message, target_date, target_time, recipient, recurring, active)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.message,
                payload.target_date,
                payload.target_time,
                payload.recipient or None,
                1 if payload.recurring else 0,
                1 if payload.active else 0,
            ),
        )
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return public_reminder(dict(row))


def update_reminder(reminder_id: int, payload: ReminderPayload) -> dict[str, Any]:
    with db_session() as conn:
        existing = conn.execute("SELECT id FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Reminder not found.")
        conn.execute(
            """
            UPDATE reminders SET
                message = ?, target_date = ?, target_time = ?, recipient = ?, recurring = ?, active = ?,
                last_sent_slot = NULL, updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                payload.message,
                payload.target_date,
                payload.target_time,
                payload.recipient or None,
                1 if payload.recurring else 0,
                1 if payload.active else 0,
                reminder_id,
            ),
        )
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
    _reminder_recipient_warnings.pop(reminder_id, None)
    return public_reminder(dict(row))


def delete_reminder(reminder_id: int) -> None:
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Reminder not found.")
    _reminder_recipient_warnings.pop(reminder_id, None)


def set_reminder_active(reminder_id: int, active: bool | None = None) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute("SELECT active FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Reminder not found.")
        was_active = bool(row["active"])
        desired = (not was_active) if active is None else bool(active)
        if desired and not was_active:
            # Re-enabling allows an already-sent one-shot reminder to run again.
            conn.execute(
                "UPDATE reminders SET active = 1, last_sent_slot = NULL, updated_at = datetime('now') WHERE id = ?",
                (reminder_id,),
            )
        else:
            conn.execute(
                "UPDATE reminders SET active = ?, updated_at = datetime('now') WHERE id = ?",
                (1 if desired else 0, reminder_id),
            )
        updated = conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
    _reminder_recipient_warnings.pop(reminder_id, None)
    return public_reminder(dict(updated))


def public_telegram_recipient(row: dict[str, Any]) -> dict[str, Any]:
    username = str(row["username"])
    return {
        "id": row["id"],
        "username": username if username.startswith("@") else f"@{username}",
        "chat_id": row["chat_id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def fetch_telegram_recipients() -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM telegram_recipients ORDER BY username COLLATE NOCASE, id"
        ).fetchall()
    return [public_telegram_recipient(dict(row)) for row in rows]


def upsert_telegram_recipient(payload: TelegramRecipientPayload) -> dict[str, Any]:
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO telegram_recipients (username, chat_id)
            VALUES (?, ?)
            ON CONFLICT(username) DO UPDATE SET
                chat_id = excluded.chat_id,
                updated_at = datetime('now')
            """,
            (payload.username, payload.chat_id),
        )
        row = conn.execute(
            "SELECT * FROM telegram_recipients WHERE username = ?",
            (payload.username,),
        ).fetchone()
    return public_telegram_recipient(dict(row))


def update_telegram_recipient(
    identifier: str | int,
    payload: TelegramRecipientPayload,
) -> dict[str, Any]:
    with db_session() as conn:
        text = str(identifier).strip()
        if text.isdigit():
            existing = conn.execute(
                "SELECT * FROM telegram_recipients WHERE id = ?",
                (int(text),),
            ).fetchone()
        else:
            existing = conn.execute(
                "SELECT * FROM telegram_recipients WHERE username = ?",
                (text.lstrip("@"),),
            ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Telegram recipient mapping not found.")
        conflict = conn.execute(
            "SELECT id FROM telegram_recipients WHERE username = ? AND id != ?",
            (payload.username, existing["id"]),
        ).fetchone()
        if conflict:
            raise HTTPException(
                status_code=409,
                detail="Another mapping already uses that username.",
            )
        old_username = str(existing["username"])
        conn.execute(
            """
            UPDATE telegram_recipients
            SET username = ?, chat_id = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (payload.username, payload.chat_id, existing["id"]),
        )
        if old_username.lower() != payload.username.lower():
            conn.execute(
                """
                UPDATE reminders SET recipient = ?, updated_at = datetime('now')
                WHERE recipient IN (?, ?)
                """,
                (f"@{payload.username}", f"@{old_username}", old_username),
            )
        row = conn.execute(
            "SELECT * FROM telegram_recipients WHERE id = ?",
            (existing["id"],),
        ).fetchone()
    return public_telegram_recipient(dict(row))


def delete_telegram_recipient(recipient_id: int) -> None:
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM telegram_recipients WHERE id = ?", (recipient_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Telegram recipient mapping not found.")


def parse_telegram_chat_id_line(line: str) -> dict[str, Any] | None:
    chat_match = TELEGRAM_LOGGED_CHAT_ID_RE.search(line)
    if not chat_match:
        return None
    username_match = TELEGRAM_LOGGED_USERNAME_RE.search(line)
    timestamp_match = TELEGRAM_LOG_TIMESTAMP_RE.match(line.strip())
    return {
        "chat_id": chat_match.group(1),
        "username": f"@{username_match.group(1)}" if username_match else "",
        "timestamp": timestamp_match.group(1) if timestamp_match else "",
        "raw": line.strip(),
    }


def fetch_recent_telegram_chat_ids() -> dict[str, Any]:
    import subprocess

    try:
        result = subprocess.run(
            [*_host_shell_prefix(), "/bin/sh", "-c", TELEGRAM_LOG_COMMAND],
            capture_output=True,
            text=True,
            timeout=TELEGRAM_LOG_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "entries": [],
            "count": 0,
            "message": "Timed out while reading the telegram-bot journal.",
        }
    except OSError as exc:
        return {
            "ok": False,
            "entries": [],
            "count": 0,
            "message": f"Could not read the telegram-bot journal: {exc}",
        }

    # grep exits 1 when there are no matching lines, which is not an error here.
    if result.returncode not in (0, 1):
        output = (result.stderr or result.stdout or "").strip()
        message = output.splitlines()[-1] if output else "Could not read telegram-bot logs."
        return {"ok": False, "entries": [], "count": 0, "message": message}

    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in reversed(result.stdout.splitlines()):
        entry = parse_telegram_chat_id_line(line)
        if not entry or entry["chat_id"] in seen:
            continue
        seen.add(entry["chat_id"])
        entries.append(entry)
    return {"ok": True, "entries": entries, "count": len(entries), "message": ""}


def resolve_reminder_chat_id(recipient: str | None, default_chat_id: str | None) -> str | None:
    value = (recipient or "").strip()
    if not value:
        return (default_chat_id or "").strip() or None
    if TELEGRAM_CHAT_ID_RE.fullmatch(value):
        return value
    username = value[1:] if value.startswith("@") else value
    try:
        with db_session() as conn:
            row = conn.execute(
                "SELECT chat_id FROM telegram_recipients WHERE username = ?",
                (username,),
            ).fetchone()
    except Exception:
        logger.warning("Telegram recipient lookup failed for %s", value, exc_info=True)
        return None
    if not row:
        return None
    return str(row["chat_id"]).strip() or None


def claim_reminder_slot(reminder_id: int, slot: str) -> bool:
    with db_session() as conn:
        cursor = conn.execute(
            """
            UPDATE reminders
            SET last_sent_slot = ?, updated_at = datetime('now')
            WHERE id = ? AND (last_sent_slot IS NULL OR last_sent_slot != ?)
            """,
            (slot, reminder_id, slot),
        )
        return cursor.rowcount > 0


def release_reminder_slot(reminder_id: int, slot: str) -> None:
    with db_session() as conn:
        conn.execute(
            "UPDATE reminders SET last_sent_slot = NULL WHERE id = ? AND last_sent_slot = ?",
            (reminder_id, slot),
        )


def mark_reminder_sent(
    reminder_id: int,
    recurring: bool,
    next_date: str,
    slot: str,
    target_date: str,
    target_time: str,
) -> None:
    with db_session() as conn:
        if recurring:
            conn.execute(
                """
                UPDATE reminders
                SET target_date = ?, last_sent_slot = ?, updated_at = datetime('now')
                WHERE id = ? AND active = 1 AND target_date = ? AND target_time = ?
                """,
                (next_date, slot, reminder_id, target_date, target_time),
            )
        else:
            conn.execute(
                """
                UPDATE reminders
                SET active = 0, last_sent_slot = ?, updated_at = datetime('now')
                WHERE id = ? AND target_date = ? AND target_time = ?
                """,
                (slot, reminder_id, target_date, target_time),
            )


async def process_due_reminders() -> None:
    cfg = load_alert_settings()
    if not cfg.get("telegram_bot_token"):
        return
    tz = _reminder_timezone(cfg)
    now_local = datetime.now(tz).replace(tzinfo=None)
    default_chat_id = cfg.get("telegram_chat_id") or ""
    due: list[tuple[datetime, dict[str, Any]]] = []
    for reminder in await asyncio.to_thread(fetch_reminders, True):
        moment = _parse_reminder_moment(reminder["target_date"], reminder["target_time"])
        if moment is not None and moment <= now_local:
            due.append((moment, reminder))
    due.sort(key=lambda item: item[0])
    for moment, reminder in due:
        slot = f"{reminder['target_date']} {reminder['target_time']}"
        if not await asyncio.to_thread(claim_reminder_slot, reminder["id"], slot):
            continue
        chat_id = await asyncio.to_thread(
            resolve_reminder_chat_id,
            reminder.get("recipient"),
            default_chat_id,
        )
        if not chat_id:
            if _reminder_recipient_warnings.get(reminder["id"]) != slot:
                logger.warning(
                    "Reminder %s skipped: Telegram recipient %s is not mapped to a chat ID",
                    reminder["id"],
                    reminder.get("recipient") or "(default)",
                )
                _reminder_recipient_warnings[reminder["id"]] = slot
            await asyncio.to_thread(release_reminder_slot, reminder["id"], slot)
            continue
        if not await send_reminder(reminder["message"], chat_id):
            await asyncio.to_thread(release_reminder_slot, reminder["id"], slot)
            logger.warning("Reminder %s could not be delivered via Telegram", reminder["id"])
            continue
        _reminder_recipient_warnings.pop(reminder["id"], None)
        recurring = bool(reminder["recurring"])
        next_date = ""
        if recurring:
            next_date = _next_recurring_date(moment, datetime.now(tz).replace(tzinfo=None))
        await asyncio.to_thread(
            mark_reminder_sent,
            reminder["id"],
            recurring,
            next_date,
            slot,
            reminder["target_date"],
            reminder["target_time"],
        )
        logger.info("Sent reminder %s", reminder["id"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    bootstrap()
    stop_event = asyncio.Event()

    async def monitor_loop() -> None:
        interval = max(30, min(settings.health_interval_seconds, 60))
        while not stop_event.is_set():
            apps = fetch_apps()
            results = await check_apps(apps)
            await process_alerts(apps, results)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue

    async def metrics_loop() -> None:
        interval = max(30, min(settings.health_interval_seconds, 60))
        while not stop_event.is_set():
            try:
                sample = await asyncio.to_thread(collect_resource_metrics)
                await asyncio.to_thread(record_metrics, sample)
            except Exception:
                logger.warning("System metric sampling failed", exc_info=True)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue

    async def warm_server_info() -> None:
        try:
            await asyncio.to_thread(collect_server_info)
        except Exception:
            logger.warning("Server info prewarm failed", exc_info=True)

    async def reminder_loop() -> None:
        while not stop_event.is_set():
            try:
                await process_due_reminders()
            except Exception:
                logger.warning("Reminder check failed", exc_info=True)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=REMINDER_LOOP_SECONDS)
            except asyncio.TimeoutError:
                continue

    task = asyncio.create_task(monitor_loop())
    metrics_task = asyncio.create_task(metrics_loop())
    warm_task = asyncio.create_task(warm_server_info())
    reminder_task = asyncio.create_task(reminder_loop())
    yield
    stop_event.set()
    task.cancel()
    metrics_task.cancel()
    warm_task.cancel()
    reminder_task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    try:
        await metrics_task
    except asyncio.CancelledError:
        pass
    try:
        await reminder_task
    except asyncio.CancelledError:
        pass
    await close_http_client()


app = FastAPI(title="Home Server Dashboard", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=6)

STATIC_CACHEABLE = (".css", ".js", ".svg", ".ico", ".png", ".woff", ".woff2", ".jpg", ".jpeg", ".webp")
HTML_PATHS = {"/", "/index.html", "/admin", "/admin.html"}


def cache_control_for(path: str, has_version: bool) -> str:
    if path.startswith("/api/"):
        return "no-store"
    if path.startswith("/static/"):
        if not path.lower().endswith(STATIC_CACHEABLE):
            return "no-store"
        # Versioned asset URLs can be cached hard; unversioned ones revalidate often.
        return "public, max-age=604800, immutable" if has_version else "public, max-age=300"
    if path in HTML_PATHS or path == "/sw.js":
        return "no-cache"
    if path == "/manifest.json" or path.startswith("/icons/"):
        return "public, max-age=86400"
    return "no-store"


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    path = request.url.path
    response.headers["Cache-Control"] = cache_control_for(path, bool(request.query_params.get("v")))
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; connect-src 'self'; manifest-src 'self'; worker-src 'self'; frame-ancestors 'none'"
    )
    if (
        not path.startswith("/static/")
        and not request.cookies.get(CSRF_COOKIE_NAME)
        and current_user(request)
    ):
        response.set_cookie(
            CSRF_COOKIE_NAME,
            secrets.token_urlsafe(32),
            httponly=False,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )
    return response


async def collect_status(kind: str | None = None, refresh: bool = False) -> list[dict[str, Any]]:
    rows = fetch_apps(kind, visible_only=True)
    if refresh and rows:
        results = await check_apps(rows)
        await process_alerts(rows, results)
    return with_history(statuses_for(rows))


def statuses_for(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for row in rows:
        kind_name = row.get("kind") or "application"
        cached = cache_for(kind_name).get(row["id"])
        results.append(cached or empty_status(row["id"], "Waiting for first check", kind_name))
    return results


def with_history(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = summaries_for([item["id"] for item in items])
    decorated = []
    for item in items:
        payload = dict(item)
        hist = summaries.get(item["id"], {})
        payload["uptime_24h"] = hist.get("uptime_24h")
        payload["uptime_7d"] = hist.get("uptime_7d")
        payload["avg_latency_ms"] = hist.get("avg_latency_ms")
        payload["sparkline"] = hist.get("sparkline") or []
        decorated.append(payload)
    return decorated


def count_states(items: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {"online": 0, "offline": 0, "unknown": 0}
    for item in items:
        state = item.get("status") if item.get("status") in counts else "unknown"
        counts[state] += 1
    counts["total"] = len(items)
    return counts


def _format_token_count(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def read_freellm_usage() -> dict[str, Any]:
    try:
        payload = json.loads(FREELLM_USAGE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"available": False}
    if not isinstance(payload, dict):
        return {"available": False}
    tokens = payload.get("tokens")
    requests = payload.get("requests")
    if not isinstance(tokens, int) or isinstance(tokens, bool):
        return {"available": False}
    if not isinstance(requests, int) or isinstance(requests, bool):
        return {"available": False}
    if tokens < 0 or requests < 0:
        return {"available": False}
    month = payload.get("month")
    month = month.strip() if isinstance(month, str) else ""
    formatted = payload.get("formatted")
    formatted = formatted.strip() if isinstance(formatted, str) else ""
    return {
        "available": True,
        "month": month,
        "tokens": tokens,
        "requests": requests,
        "formatted": formatted or _format_token_count(tokens),
    }


def _instabox_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        return None
    return round(number, 2)


def _instabox_usage(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    used = _instabox_number(value.get("used_gb"))
    total = _instabox_number(value.get("total_gb"))
    if used is None or total is None or total <= 0:
        return None
    percent = _instabox_number(value.get("percent"))
    if percent is None:
        percent = round(min(used / total * 100, 100), 2)
    return {
        "used_gb": used,
        "total_gb": total,
        "percent": min(percent, 100),
    }


def _read_instabox_status(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"available": False}
    if not isinstance(payload, dict) or payload.get("available") is not True:
        return {"available": False}
    updated_at = payload.get("updated_at")
    updated_at = updated_at.strip() if isinstance(updated_at, str) else ""
    return {
        "available": True,
        "updated_at": updated_at,
        "cpu_percent": _instabox_number(payload.get("cpu_percent")),
        "memory": _instabox_usage(payload.get("memory")),
        "disk_root": _instabox_usage(payload.get("disk_root")),
        "disk_data": _instabox_usage(payload.get("disk_data")),
    }


def read_instabox_status() -> dict[str, Any]:
    return _read_instabox_status(INSTABOX_STATUS_PATH)


def read_instabox_rasp2nc_status() -> dict[str, Any]:
    return _read_instabox_status(INSTABOX_RASP2NC_STATUS_PATH)


def _instabox_refresh_key(target: str) -> str:
    return f"instabox_refresh_last_{target}"


def _instabox_last_refresh(target: str) -> datetime | None:
    try:
        with db_session() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?",
                (_instabox_refresh_key(target),),
            ).fetchone()
    except sqlite3.Error:
        return None
    raw = (row["value"] if row else "") or ""
    if not raw:
        return None
    try:
        stamp = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def _record_instabox_refresh(target: str) -> datetime:
    now = datetime.now(timezone.utc)
    with db_session() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (_instabox_refresh_key(target), now.isoformat(timespec="seconds")),
        )
    return now


def _instabox_cooldown_remaining(target: str) -> int:
    last = _instabox_last_refresh(target)
    if last is None:
        return 0
    elapsed = (datetime.now(timezone.utc) - last).total_seconds()
    return max(0, int(math.ceil(INSTABOX_REFRESH_COOLDOWN_SECONDS - elapsed)))


def _run_instabox_refresh_script(target: str) -> subprocess.CompletedProcess[str]:
    script = INSTABOX_REFRESH_SCRIPTS[target]
    return subprocess.run(
        ["nsenter", "-t", "1", "-m", "-u", "-i", "-n", "su", "-", "pi", "-c", script],
        capture_output=True,
        text=True,
        timeout=INSTABOX_REFRESH_TIMEOUT_SECONDS,
        check=False,
    )


INSTABOX_ERROR_LIMIT = 400


def _instabox_error_text(value: str | bytes | None) -> str:
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return " ".join((value or "").split())


def _instabox_error_message(
    stderr: str | bytes | None,
    stdout: str | bytes | None,
    fallback: str,
) -> str:
    for stream in (stderr, stdout):
        text = _instabox_error_text(stream)
        if text:
            return text[:INSTABOX_ERROR_LIMIT]
    return fallback


def _instabox_refresh_error(result: subprocess.CompletedProcess[str]) -> str:
    return _instabox_error_message(
        result.stderr,
        result.stdout,
        f"Refresh script exited with code {result.returncode}",
    )


async def read_nextcloud_status() -> dict[str, Any]:
    url = settings.nextcloud_url.strip()
    if not url:
        return {"available": False}
    parsed = urlparse(url)
    method = parsed.scheme if parsed.scheme in {"http", "https"} else "https"
    try:
        validate_health_target(url, method, None, allowed_healthcheck_hosts(), allow_public=True)
    except HealthCheckTargetError as exc:
        return {"available": False, "message": str(exc)}
    try:
        probe = await check_http(url)
    except Exception:
        return {"available": True, "online": False, "message": "Health check failed", "latency_ms": None}
    return {
        "available": True,
        "online": probe["status"] == "online",
        "status": probe["status"],
        "message": probe["message"],
        "latency_ms": probe["latency_ms"],
    }


async def read_freellmapi_status() -> dict[str, Any]:
    url = settings.freellmapi_probe_url.strip()
    if not url:
        return {"available": False}
    parsed = urlparse(url)
    method = parsed.scheme if parsed.scheme in {"http", "https"} else "http"
    try:
        validate_health_target(url, method, None, allowed_healthcheck_hosts(), allow_public=True)
    except HealthCheckTargetError as exc:
        return {"available": False, "message": str(exc)}
    try:
        probe = await check_http(url)
    except Exception:
        return {"available": True, "online": False, "message": "Health check failed", "latency_ms": None}
    return {
        "available": True,
        "online": probe["status"] == "online",
        "status": probe["status"],
        "message": probe["message"],
        "latency_ms": probe["latency_ms"],
    }


def _dashboard_status_payload(
    app_rows: list[dict[str, Any]], site_rows: list[dict[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    app_statuses = with_history(statuses_for(app_rows))
    site_statuses = with_history(statuses_for(site_rows))
    combined = app_statuses + site_statuses
    summary = count_states(combined)
    summary["uptime_24h"] = overall_uptime(
        {item["id"]: item for item in combined}
    )
    summary["alerts_enabled"] = public_alert_settings()["alert_enabled"]
    return summary, app_statuses, site_statuses


@app.get("/api/dashboard")
async def dashboard(
    refresh: bool = False,
    _: Any = Depends(require_dashboard_access),
) -> dict[str, Any]:
    rows = await asyncio.to_thread(fetch_apps, None, True)
    app_rows = [row for row in rows if (row.get("kind") or "application") != "website"]
    site_rows = [row for row in rows if row.get("kind") == "website"]
    missing = [
        row
        for row in rows
        if row["id"] not in cache_for(row.get("kind") or "application")
    ]
    if missing:
        asyncio.create_task(check_apps(missing))
    (
        (summary, app_statuses, site_statuses),
        server,
        tailscale,
        metrics,
        freellm_usage,
        instabox,
        instabox_rasp2nc,
        nextcloud,
        freellmapi,
    ) = await asyncio.gather(
        asyncio.to_thread(_dashboard_status_payload, app_rows, site_rows),
        asyncio.to_thread(collect_server_info, refresh),
        asyncio.to_thread(get_tailscale_info),
        asyncio.to_thread(metrics_series, 24),
        asyncio.to_thread(read_freellm_usage),
        asyncio.to_thread(read_instabox_status),
        asyncio.to_thread(read_instabox_rasp2nc_status),
        read_nextcloud_status(),
        read_freellmapi_status(),
    )
    return {
        "server": server,
        "summary": summary,
        "apps": [public_app(row) for row in app_rows],
        "websites": [public_app(row) for row in site_rows],
        "statuses": app_statuses,
        "website_statuses": site_statuses,
        "tailscale": tailscale,
        "metrics": metrics,
        "freellm_usage": freellm_usage,
        "instabox": instabox,
        "instabox_rasp2nc": instabox_rasp2nc,
        "nextcloud": nextcloud,
        "freellmapi": freellmapi,
    }


@app.get("/api/freellm-usage")
def get_freellm_usage(_: Any = Depends(require_dashboard_access)) -> dict[str, Any]:
    return read_freellm_usage()


@app.get("/api/instabox-status")
def get_instabox_status(_: Any = Depends(require_dashboard_access)) -> dict[str, Any]:
    return read_instabox_status()


@app.get("/api/instabox-rasp2nc-status")
def get_instabox_rasp2nc_status(_: Any = Depends(require_dashboard_access)) -> dict[str, Any]:
    return read_instabox_rasp2nc_status()


@app.post("/api/admin/instabox/{target}/refresh")
async def refresh_instabox_status(
    target: str, _: str = Depends(require_admin)
) -> dict[str, Any]:
    if target not in INSTABOX_REFRESH_SCRIPTS:
        raise HTTPException(status_code=400, detail=f"Unknown InstaBox target: {target}")
    remaining = await asyncio.to_thread(_instabox_cooldown_remaining, target)
    if remaining > 0:
        minutes = max(1, math.ceil(remaining / 60))
        raise HTTPException(
            status_code=429,
            detail={
                "message": (
                    f"{target} was refreshed less than "
                    f"{INSTABOX_REFRESH_COOLDOWN_SECONDS // 60} minutes ago. "
                    f"Try again in {minutes} minute{'s' if minutes != 1 else ''}."
                ),
                "retry_after_seconds": remaining,
            },
        )
    try:
        result = await asyncio.to_thread(_run_instabox_refresh_script, target)
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=504,
            detail={
                "ok": False,
                "target": target,
                "message": _instabox_error_message(
                    exc.stderr,
                    getattr(exc, "stdout", None) or exc.output,
                    (
                        f"{target} refresh timed out after "
                        f"{INSTABOX_REFRESH_TIMEOUT_SECONDS} seconds. "
                        "The node may be unreachable."
                    ),
                ),
            },
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "ok": False,
                "target": target,
                "message": f"Could not start the {target} refresh script on the host: {exc}",
            },
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "ok": False,
                "target": target,
                "message": f"Could not run the {target} refresh script on the host: {exc}",
            },
        ) from exc
    if result.returncode != 0:
        return JSONResponse(
            status_code=502,
            content={
                "ok": False,
                "target": target,
                "message": _instabox_refresh_error(result),
            },
        )
    status_payload = await asyncio.to_thread(
        _read_instabox_status, INSTABOX_STATUS_PATHS[target]
    )
    if not status_payload.get("available"):
        raise HTTPException(
            status_code=502,
            detail=f"The {target} refresh finished but no status data was written.",
        )
    refreshed_at = await asyncio.to_thread(_record_instabox_refresh, target)
    payload = {
        "ok": True,
        "target": target,
        "status": status_payload,
        "refreshed_at": refreshed_at.isoformat(timespec="seconds"),
        "next_allowed_in_seconds": INSTABOX_REFRESH_COOLDOWN_SECONDS,
    }
    if target == "rasp2":
        payload["freellmapi"] = await read_freellmapi_status()
    return payload


@app.get("/api/nextcloud-status")
async def get_nextcloud_status(_: Any = Depends(require_dashboard_access)) -> dict[str, Any]:
    return await read_nextcloud_status()


@app.get("/api/freellmapi-status")
async def get_freellmapi_status(_: Any = Depends(require_dashboard_access)) -> dict[str, Any]:
    return await read_freellmapi_status()


@app.get("/api/apps")
def list_apps(_: Any = Depends(require_dashboard_access)) -> dict[str, Any]:
    apps = [public_app(row) for row in fetch_apps("application", visible_only=True)]
    return {"apps": apps}


@app.get("/api/websites")
def list_websites(_: Any = Depends(require_dashboard_access)) -> dict[str, Any]:
    websites = [public_app(row) for row in fetch_apps("website", visible_only=True)]
    return {"websites": websites}


@app.get("/api/status")
async def list_status(
    refresh: bool = False,
    _: Any = Depends(require_dashboard_access),
) -> dict[str, Any]:
    return {"statuses": await collect_status("application", refresh)}


@app.get("/api/websites/status")
async def list_website_status(
    refresh: bool = False,
    _: Any = Depends(require_dashboard_access),
) -> dict[str, Any]:
    return {"statuses": await collect_status("website", refresh)}


@app.get("/api/server-info")
def server_info(
    refresh: bool = False,
    _: Any = Depends(require_dashboard_access),
) -> dict[str, Any]:
    return collect_server_info(refresh)


@app.get("/api/settings")
def get_settings(_: str = Depends(require_admin)) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = 'ui_theme'").fetchone()
    theme = row["value"] if row else settings.ui_theme
    return {"ui_theme": theme}


@app.post("/api/settings")
def update_settings(payload: dict[str, Any], _: str = Depends(require_admin)) -> dict[str, Any]:
    theme = payload.get("ui_theme", "dark")
    if theme not in ["dark", "light", "terminal", "blueprint"]:
        raise HTTPException(status_code=400, detail="Invalid theme")
    with db_session() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES('ui_theme', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (theme,),
        )
    return {"ok": True, "ui_theme": theme}


@app.get("/api/metrics/history")
def metrics_history(
    hours: int = 24,
    _: Any = Depends(require_dashboard_access),
) -> dict[str, Any]:
    return metrics_series(hours)


@app.get("/api/auth/session")
def auth_session(request: Request) -> dict[str, Any]:
    username = current_user(request)
    return {
        "authenticated": bool(username),
        "username": username,
        "csrf_token": request.cookies.get(CSRF_COOKIE_NAME),
    }


@app.post("/api/auth/login")
def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    ip = client_ip(request)
    if too_many_attempts(ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
        )
    username = payload.username.strip()
    with db_session() as conn:
        user = row_to_dict(
            conn.execute(
                "SELECT username, password_hash FROM admin_users WHERE username = ?",
                (username,),
            ).fetchone()
        )
    if not user or not verify_password(payload.password, user["password_hash"]):
        record_attempt(ip, False)
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    record_attempt(ip, True)
    csrf = set_session_cookies(response, user["username"])
    return {"ok": True, "username": user["username"], "csrf_token": csrf}


@app.post("/api/auth/logout")
def logout(response: Response) -> dict[str, Any]:
    clear_session_cookies(response)
    return {"ok": True}


@app.get("/api/user/session")
def user_session(request: Request) -> dict[str, Any]:
    user = current_dashboard_user(request)
    if user:
        return {"authenticated": True, "user": user}
    admin = current_user(request)
    if admin:
        return {
            "authenticated": True,
            "user": {"id": None, "email": None, "username": admin, "is_admin": True},
        }
    return {"authenticated": False}


@app.post("/api/user/login")
def user_login(
    payload: DashboardUserLoginRequest,
    request: Request,
    response: Response,
) -> dict[str, Any]:
    rate_key = f"user:{client_ip(request)}"
    if too_many_attempts(rate_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
        )
    with db_session() as conn:
        user = row_to_dict(
            conn.execute(
                "SELECT id, email, username, pin_hash FROM users WHERE email = ?",
                (payload.email,),
            ).fetchone()
        )
    if not user or not verify_password(payload.pin, user["pin_hash"]):
        record_attempt(rate_key, False)
        raise HTTPException(status_code=401, detail="Invalid email or PIN.")
    record_attempt(rate_key, True)
    set_dashboard_user_cookie(response, int(user["id"]))
    return {
        "authenticated": True,
        "user": {
            "id": user["id"],
            "email": user["email"],
            "username": user["username"],
        },
    }


@app.post("/api/user/logout")
def user_logout(response: Response) -> dict[str, Any]:
    clear_dashboard_user_cookie(response)
    clear_session_cookies(response)
    return {"ok": True}


def _host_run(args: list[str], timeout: int = 5):
    import shutil
    import subprocess

    nsenter = shutil.which("nsenter")
    attempts = []
    if nsenter and Path("/proc/1/ns/mnt").exists():
        attempts.append([nsenter, "-t", "1", "-m", "-u", "-i", "-n", "--", *args])
        attempts.append([nsenter, "-t", "1", "-m", "--", *args])
    attempts.append(args)
    last = None
    for command in attempts:
        last = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if last.returncode == 0:
            return last
    return last


def _host_shell_prefix() -> list[str]:
    import shutil
    import subprocess

    nsenter = shutil.which("nsenter")
    if nsenter and Path("/proc/1/ns/mnt").exists():
        for flags in (["-t", "1", "-m", "-u", "-i", "-n", "--"], ["-t", "1", "-m", "--"]):
            try:
                probe = subprocess.run(
                    [nsenter, *flags, "true"],
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
            except (OSError, subprocess.SubprocessError):
                continue
            if probe.returncode == 0:
                return [nsenter, *flags]
    return []


def _run_shell_command(command: str) -> dict[str, Any]:
    import os
    import signal
    import subprocess
    import threading

    try:
        process = subprocess.Popen(
            [*_host_shell_prefix(), "/bin/sh", "-c", command],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not run command: {exc}") from exc

    captured = bytearray()
    truncated = False

    def drain() -> None:
        nonlocal truncated
        try:
            while True:
                chunk = process.stdout.read(4096)
                if not chunk:
                    return
                if len(captured) >= COMMAND_OUTPUT_LIMIT:
                    truncated = True
                    continue
                remaining = COMMAND_OUTPUT_LIMIT - len(captured)
                captured.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    truncated = True
        except (OSError, ValueError):
            return

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        process.wait(timeout=COMMAND_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as exc:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        raise HTTPException(
            status_code=504,
            detail=f"Command timed out after {COMMAND_TIMEOUT_SECONDS} seconds.",
        ) from exc
    reader.join(timeout=5)

    output = captured.decode("utf-8", "replace").strip()
    if truncated:
        output = f"{output}\n… output truncated".strip()
    return {
        "ok": process.returncode == 0,
        "returncode": process.returncode,
        "output": output,
    }


def _clear_server_cache() -> None:
    from .serverinfo import invalidate_server_info_cache

    invalidate_server_info_cache()


@app.post("/api/usb/unmount")
def unmount_usb(payload: UnmountPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    import subprocess

    mountpoint = payload.mountpoint.strip()
    device = payload.device.strip()
    if not mountpoint.startswith("/") or mountpoint in {"/", "/boot", "/boot/firmware"}:
        raise HTTPException(status_code=400, detail="Refusing to unmount that path")
    if not device.startswith("/dev/"):
        raise HTTPException(status_code=400, detail="Invalid block device")
    try:
        result = _host_run(["findmnt", "-n", "-o", "SOURCE,TARGET", mountpoint], timeout=5)
        output = f"{(result.stdout if result else '') or ''}\n{(result.stderr if result else '') or ''}"
        if not result or result.returncode != 0 or mountpoint not in output:
            raise HTTPException(status_code=400, detail="Mountpoint not found or not mounted")
        if device not in output and Path(device).name not in output:
            raise HTTPException(status_code=400, detail="Device does not match the mounted path")
        result = _host_run(["umount", mountpoint], timeout=10)
        if result is None or result.returncode != 0:
            result = _host_run(["umount", "-l", mountpoint], timeout=10)
        if result is None or result.returncode != 0:
            detail = ((result.stderr if result else "") or (result.stdout if result else "") or "Unmount failed").strip()
            raise HTTPException(status_code=500, detail=detail)
        still = _host_run(["findmnt", "-n", "-o", "TARGET", "--target", mountpoint], timeout=5)
        if still and still.returncode == 0 and mountpoint in (still.stdout or ""):
            raise HTTPException(status_code=500, detail="Drive is still mounted")
        from .serverinfo import hide_usb_mount, record_usb_activity

        hide_usb_mount(mountpoint)
        _clear_server_cache()
        last_activity = record_usb_activity()
        return {
            "ok": True,
            "message": f"Successfully unmounted {device} from {mountpoint}",
            "last_activity": last_activity,
        }
    except HTTPException:
        raise
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=500, detail="Unmount operation timed out")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unmount failed: {exc}")


USB_MOUNTPOINT = "/mnt/usb"


def _host_output(result) -> str:
    if not result:
        return ""
    return f"{result.stdout or ''}\n{result.stderr or ''}"


def _mountpoint_busy(mountpoint: str) -> bool:
    result = _host_run(["findmnt", "-n", "-o", "TARGET", "--target", mountpoint], timeout=5)
    return bool(result and result.returncode == 0 and mountpoint in (result.stdout or ""))


@app.post("/api/usb/mount")
def mount_usb(_: str = Depends(require_admin)) -> dict[str, Any]:
    import subprocess

    mountpoint = USB_MOUNTPOINT
    try:
        from .serverinfo import record_usb_activity, unhide_usb_mount

        if _mountpoint_busy(mountpoint):
            unhide_usb_mount(mountpoint)
            _clear_server_cache()
            last_activity = record_usb_activity()
            return {
                "ok": True,
                "message": f"Already mounted at {mountpoint}",
                "last_activity": last_activity,
            }
        prepared = _host_run(["mkdir", "-p", mountpoint], timeout=5)
        if prepared is None or prepared.returncode != 0:
            detail = (_host_output(prepared) or "Could not create mountpoint").strip()
            raise HTTPException(status_code=500, detail=detail)
        result = _host_run(["mount", mountpoint], timeout=15)
        if result is None or result.returncode != 0:
            detail = (_host_output(result) or "Mount failed").strip()
            raise HTTPException(status_code=500, detail=detail)
        if not _mountpoint_busy(mountpoint):
            raise HTTPException(status_code=500, detail="Mount did not attach a filesystem")
        unhide_usb_mount(mountpoint)
        _clear_server_cache()
        last_activity = record_usb_activity()
        return {
            "ok": True,
            "message": f"Successfully mounted {mountpoint}",
            "last_activity": last_activity,
        }
    except HTTPException:
        raise
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=500, detail="Mount operation timed out")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Mount failed: {exc}")


@app.post("/api/bluetooth/power")
def set_bluetooth_power_endpoint(payload: BluetoothPowerPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    from .serverinfo import get_bluetooth_last_activity, set_bluetooth_power

    ok, message = set_bluetooth_power(payload.enabled)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    _clear_server_cache()
    return {
        "ok": True,
        "enabled": payload.enabled,
        "message": message or f"Bluetooth turned {'on' if payload.enabled else 'off'}",
        "last_activity": get_bluetooth_last_activity(),
    }


@app.post("/api/wifi/power")
def set_wifi_power_endpoint(payload: WiFiPowerPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    from .serverinfo import get_wifi_last_activity, set_wifi_power

    if not payload.enabled and not _ethernet_connected():
        raise HTTPException(
            status_code=409,
            detail=(
                "Refusing to turn off Wi-Fi while the wired connection (eth0) is down: "
                "the dashboard would become unreachable. Switch the wlan0 profile instead."
            ),
        )
    ok, message = set_wifi_power(payload.enabled)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    _clear_server_cache()
    return {
        "ok": True,
        "enabled": payload.enabled,
        "message": message or f"Wi-Fi turned {'on' if payload.enabled else 'off'}",
        "last_activity": get_wifi_last_activity(),
    }


def get_wifi_info() -> dict[str, Any]:
    from .serverinfo import collect_wifi

    return collect_wifi()


def get_tailscale_info() -> dict[str, Any]:
    from .serverinfo import collect_tailscale

    return collect_tailscale()


@app.post("/api/admin/tailscale/toggle")
def toggle_tailscale(
    payload: TailscaleTogglePayload, username: str = Depends(require_admin)
) -> dict[str, Any]:
    from .serverinfo import (
        get_tailscale_last_activity,
        set_tailscale_active,
    )

    enabled = payload.state == "on"
    if not enabled:
        password = payload.password or ""
        if not password.strip():
            raise HTTPException(
                status_code=400,
                detail="Admin password is required to turn Tailscale off.",
            )
        with db_session() as conn:
            user = row_to_dict(
                conn.execute(
                    "SELECT password_hash FROM admin_users WHERE username = ?",
                    (username,),
                ).fetchone()
            )
        if not user or not verify_password(password, user["password_hash"]):
            raise HTTPException(status_code=403, detail="Invalid admin password.")

    ok, message = set_tailscale_active(enabled)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    _clear_server_cache()
    info = get_tailscale_info()
    return {
        "ok": True,
        "state": payload.state,
        "active": bool(info.get("active")),
        "message": message or f"Tailscale turned {'on' if enabled else 'off'}",
        "tailscale": info,
        "last_activity": get_tailscale_last_activity(),
    }


def _host_run_once(args: list[str], timeout: int):
    import subprocess

    # _host_run retries every namespace variant; a slow nmcli call must not be
    # multiplied by those retries when a request is waiting on it.
    return subprocess.run(
        [*_host_shell_prefix(), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _nmcli_result(args: list[str], timeout: int = 60, label: str = "Wi-Fi command"):
    import subprocess

    try:
        return _host_run_once(["nmcli", *args], timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=504,
            detail=f"{label} timed out after {timeout} seconds.",
        ) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not run nmcli: {exc}") from exc


def _wifi_command_error(result, fallback: str) -> str:
    if result is None:
        return fallback
    output = f"{result.stdout or ''}\n{result.stderr or ''}".strip()
    return output or fallback


def _wifi_command_timed_out(result) -> bool:
    if result is None:
        return True
    if result.returncode == 3:  # nmcli "timeout expired"
        return True
    output = f"{result.stdout or ''}\n{result.stderr or ''}".lower()
    return "timed out" in output or "timeout expired" in output


def _require_nmcli(args: list[str], timeout: int = 60, fallback: str = "Wi-Fi command failed."):
    result = _nmcli_result(args, timeout=timeout, label=fallback.rstrip("."))
    if result is None or result.returncode != 0:
        raise HTTPException(status_code=400, detail=_wifi_command_error(result, fallback))
    return result


def _recover_wifi_radio() -> None:
    """Clear rfkill soft blocks and re-enable the radio before Wi-Fi actions."""
    import subprocess

    try:
        _host_run(["rfkill", "unblock", "wifi"], timeout=10)
    except (OSError, subprocess.SubprocessError):
        logger.warning("rfkill unblock wifi failed", exc_info=True)
    _require_nmcli(
        ["radio", "wifi", "on"],
        timeout=20,
        fallback="Could not enable the Wi-Fi radio.",
    )


def _scan_wifi() -> None:
    result = _nmcli_result(
        ["-w", str(WIFI_SCAN_TIMEOUT_SECONDS), "device", "wifi", "list", "--rescan", "yes"],
        timeout=WIFI_SCAN_TIMEOUT_SECONDS + 15,
        label="Wi-Fi scan",
    )
    if result is None or result.returncode != 0:
        if _wifi_command_timed_out(result):
            raise HTTPException(
                status_code=504,
                detail=f"Wi-Fi scan timed out after {WIFI_SCAN_TIMEOUT_SECONDS} seconds. Try again.",
            )
        raise HTTPException(status_code=400, detail=_wifi_command_error(result, "Wi-Fi rescan failed."))


def _wifi_activation_error(result, ssid: str) -> HTTPException:
    if _wifi_command_timed_out(result):
        return HTTPException(
            status_code=504,
            detail=(
                f"Activating {ssid} timed out after {WIFI_ACTIVATION_TIMEOUT_SECONDS} seconds. "
                "The access point may be out of range or not responding."
            ),
        )
    return HTTPException(
        status_code=400,
        detail=_wifi_command_error(result, f"Could not connect to {ssid}."),
    )


def _ethernet_connected() -> bool:
    from .serverinfo import wired_connection_active

    return wired_connection_active()


@app.post("/api/admin/wifi/rescan")
def rescan_wifi(_: str = Depends(require_admin)) -> dict[str, Any]:
    from .serverinfo import invalidate_wifi_cache, record_wifi_activity

    _recover_wifi_radio()
    _scan_wifi()
    invalidate_wifi_cache()
    record_wifi_activity()
    _clear_server_cache()
    return {"ok": True, "wifi": get_wifi_info()}


@app.post("/api/admin/wifi/connect")
def connect_wifi(payload: WiFiConnectPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    from .serverinfo import (
        invalidate_wifi_cache,
        record_wifi_activity,
        wifi_saved_networks,
        wifi_visible_networks,
    )

    ssid = payload.ssid
    _recover_wifi_radio()
    saved = set(wifi_saved_networks())
    visible = set(wifi_visible_networks())
    if ssid not in visible and ssid not in saved:
        _scan_wifi()
        visible = set(wifi_visible_networks())
        if ssid not in visible:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{ssid} is not broadcasting right now. Move the Raspberry Pi closer "
                    "to the access point, rescan, and try again."
                ),
            )
    activation_timeout = WIFI_ACTIVATION_TIMEOUT_SECONDS
    subprocess_timeout = activation_timeout + 15
    if payload.password is not None:
        result = _nmcli_result(
            [
                "-w",
                str(activation_timeout),
                "device",
                "wifi",
                "connect",
                ssid,
                "password",
                payload.password,
                "ifname",
                WIFI_INTERFACE,
            ],
            timeout=subprocess_timeout,
            label=f"Connecting to {ssid}",
        )
    else:
        result = _nmcli_result(
            ["-w", str(activation_timeout), "connection", "up", ssid],
            timeout=subprocess_timeout,
            label=f"Activating {ssid}",
        )
        if (
            result is not None
            and result.returncode != 0
            and not _wifi_command_timed_out(result)
            and ssid in wifi_visible_networks()
        ):
            # A saved profile can be stale; retry once against the live scan
            # entry. Never retry after a timeout, which would double the wait.
            result = _nmcli_result(
                [
                    "-w",
                    str(activation_timeout),
                    "device",
                    "wifi",
                    "connect",
                    ssid,
                    "ifname",
                    WIFI_INTERFACE,
                ],
                timeout=subprocess_timeout,
                label=f"Connecting to {ssid}",
            )
    if result is None or result.returncode != 0:
        raise _wifi_activation_error(result, ssid)
    invalidate_wifi_cache()
    record_wifi_activity()
    _clear_server_cache()
    return {"ok": True, "wifi": get_wifi_info()}


@app.get("/api/admin/users")
def admin_list_users(_: str = Depends(require_admin)) -> dict[str, Any]:
    return {"users": fetch_dashboard_users()}


@app.post("/api/admin/users")
def create_dashboard_user(
    payload: DashboardUserPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    if not payload.pin:
        raise HTTPException(status_code=422, detail="PIN is required.")
    with db_session() as conn:
        duplicate = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (payload.email,),
        ).fetchone()
        if duplicate:
            raise HTTPException(status_code=409, detail="A user with that email already exists.")
        try:
            cursor = conn.execute(
                "INSERT INTO users (email, username, pin_hash, note, description) VALUES (?, ?, ?, ?, ?)",
                (
                    payload.email,
                    payload.username,
                    hash_password(payload.pin),
                    (payload.note or "").strip(),
                    (payload.description or "").strip(),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409, detail="A user with that email already exists."
            ) from exc
        user = fetch_dashboard_user_row(conn, int(cursor.lastrowid))
    return {"user": user}


@app.put("/api/admin/users/{user_id}")
def update_dashboard_user(
    user_id: int,
    payload: DashboardUserPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    with db_session() as conn:
        if fetch_dashboard_user_row(conn, user_id) is None:
            raise HTTPException(status_code=404, detail="User not found.")
        duplicate = conn.execute(
            "SELECT id FROM users WHERE email = ? AND id != ?",
            (payload.email, user_id),
        ).fetchone()
        if duplicate:
            raise HTTPException(status_code=409, detail="A user with that email already exists.")
        try:
            note = (payload.note or "").strip()
            description = (payload.description or "").strip()
            if payload.pin:
                conn.execute(
                    """
                    UPDATE users
                    SET email = ?, username = ?, pin_hash = ?, note = ?, description = ?, updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (payload.email, payload.username, hash_password(payload.pin), note, description, user_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE users
                    SET email = ?, username = ?, note = ?, description = ?, updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (payload.email, payload.username, note, description, user_id),
                )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409, detail="A user with that email already exists."
            ) from exc
        user = fetch_dashboard_user_row(conn, user_id)
    return {"user": user}


@app.delete("/api/admin/users/{user_id}")
def delete_dashboard_user(user_id: int, _: str = Depends(require_admin)) -> dict[str, Any]:
    with db_session() as conn:
        if fetch_dashboard_user_row(conn, user_id) is None:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    return {"ok": True}


@app.get("/api/admin/apps")
def admin_list_apps(_: str = Depends(require_admin)) -> dict[str, Any]:
    return {"apps": [admin_app(row) for row in fetch_apps("application")]}


@app.get("/api/admin/websites")
def admin_list_websites(_: str = Depends(require_admin)) -> dict[str, Any]:
    return {"websites": [admin_app(row) for row in fetch_apps("website")]}


def set_visibility(app_id: int, kind: str, visible: bool) -> dict[str, Any]:
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM apps WHERE id = ?", (app_id,)).fetchone()
        if not existing or existing["kind"] != kind:
            raise HTTPException(status_code=404, detail="Entry not found.")
        conn.execute(
            "UPDATE apps SET visible = ?, updated_at = datetime('now') WHERE id = ?",
            (1 if visible else 0, app_id),
        )
        row = dict(conn.execute("SELECT * FROM apps WHERE id = ?", (app_id,)).fetchone())
    return admin_app(row)


@app.put("/api/admin/reorder")
def reorder_apps(payload: ReorderPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    with db_session() as conn:
        for index, app_id in enumerate(payload.ids, start=1):
            conn.execute(
                "UPDATE apps SET display_order = ?, updated_at = datetime('now') WHERE id = ?",
                (index, app_id),
            )
    return {"ok": True}


@app.post("/api/admin/apps")
def create_app(payload: AppPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    payload.kind = "application"
    validate_payload(payload)
    return {"app": insert_entry(payload)}


@app.put("/api/admin/apps/{app_id}")
def update_app(app_id: int, payload: AppPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    payload.kind = "application"
    validate_payload(payload)
    return {"app": update_entry(app_id, payload)}


@app.delete("/api/admin/apps/{app_id}")
def delete_app(app_id: int, _: str = Depends(require_admin)) -> dict[str, Any]:
    delete_entry(app_id, "application")
    return {"ok": True}


@app.put("/api/admin/apps/{app_id}/visibility")
def set_app_visibility(
    app_id: int,
    payload: VisibilityPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    return {"app": set_visibility(app_id, "application", payload.visible)}


@app.get("/api/admin/run-commands")
def admin_list_run_commands(_: str = Depends(require_admin)) -> dict[str, Any]:
    return {"commands": fetch_run_commands()}


@app.post("/api/admin/run-commands")
def create_run_command(
    payload: RunCommandEntryPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    return {"command": insert_run_command(payload)}


@app.put("/api/admin/run-commands/{command_id}")
def edit_run_command(
    command_id: int,
    payload: RunCommandEntryPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    return {"command": update_run_command(command_id, payload)}


@app.delete("/api/admin/run-commands/{command_id}")
def remove_run_command(command_id: int, _: str = Depends(require_admin)) -> dict[str, Any]:
    delete_run_command(command_id)
    return {"ok": True}


@app.get("/api/admin/telegram-recipients")
def admin_list_telegram_recipients(_: str = Depends(require_admin)) -> dict[str, Any]:
    return {"recipients": fetch_telegram_recipients()}


@app.get("/api/admin/telegram-recipients/lookup")
def admin_lookup_telegram_chat_ids(_: str = Depends(require_admin)) -> dict[str, Any]:
    return fetch_recent_telegram_chat_ids()


@app.post("/api/admin/telegram-recipients")
def save_telegram_recipient(
    payload: TelegramRecipientPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    recipient = upsert_telegram_recipient(payload)
    return {"recipient": recipient, "recipients": fetch_telegram_recipients()}


@app.put("/api/admin/telegram-recipients/{recipient_id}")
def edit_telegram_recipient(
    recipient_id: str,
    payload: TelegramRecipientPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    recipient = update_telegram_recipient(recipient_id, payload)
    return {"recipient": recipient, "recipients": fetch_telegram_recipients()}


@app.delete("/api/admin/telegram-recipients/{recipient_id}")
def remove_telegram_recipient(recipient_id: int, _: str = Depends(require_admin)) -> dict[str, Any]:
    delete_telegram_recipient(recipient_id)
    return {"ok": True, "recipients": fetch_telegram_recipients()}


@app.get("/api/admin/reminders")
def admin_list_reminders(_: str = Depends(require_admin)) -> dict[str, Any]:
    return {"reminders": fetch_reminders()}


@app.post("/api/admin/reminders")
def create_reminder(payload: ReminderPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    return {"reminder": insert_reminder(payload)}


@app.put("/api/admin/reminders/{reminder_id}")
def edit_reminder(
    reminder_id: int,
    payload: ReminderPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    return {"reminder": update_reminder(reminder_id, payload)}


@app.delete("/api/admin/reminders/{reminder_id}")
def remove_reminder(reminder_id: int, _: str = Depends(require_admin)) -> dict[str, Any]:
    delete_reminder(reminder_id)
    return {"ok": True}


@app.patch("/api/admin/reminders/{reminder_id}/toggle")
def toggle_reminder(
    reminder_id: int,
    payload: ReminderTogglePayload | None = None,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    return {"reminder": set_reminder_active(reminder_id, payload.active if payload else None)}


@app.post("/api/admin/apps/{app_id}/run")
async def run_app_command(
    app_id: int,
    payload: RunCommandPayload,
    username: str = Depends(require_admin),
) -> dict[str, Any]:
    with db_session() as conn:
        existing = conn.execute(
            "SELECT id FROM apps WHERE id = ? AND kind = 'application'",
            (app_id,),
        ).fetchone()
        command_row = conn.execute(
            "SELECT id, name, command FROM run_commands WHERE id = ?",
            (payload.command_id,),
        ).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Application not found.")
    if not command_row:
        raise HTTPException(status_code=404, detail="Run command not found.")
    try:
        command = ensure_command_allowed(command_row["command"])
    except CommandNotAllowed as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    logger.info(
        "Admin %s ran command %s (%s) for app %s",
        username,
        command_row["id"],
        command_row["name"],
        app_id,
    )
    result = await asyncio.to_thread(_run_shell_command, command)
    cache_for("application").pop(app_id, None)
    return result


@app.post("/api/admin/websites")
def create_website(payload: AppPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    payload.kind = "website"
    if payload.icon == "layout-grid":
        payload.icon = "globe"
    validate_payload(payload)
    return {"website": insert_entry(payload)}


@app.put("/api/admin/websites/{app_id}")
def update_website(app_id: int, payload: AppPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    payload.kind = "website"
    validate_payload(payload)
    return {"website": update_entry(app_id, payload)}


@app.delete("/api/admin/websites/{app_id}")
def delete_website(app_id: int, _: str = Depends(require_admin)) -> dict[str, Any]:
    delete_entry(app_id, "website")
    return {"ok": True}


@app.put("/api/admin/websites/{app_id}/visibility")
def set_website_visibility(
    app_id: int,
    payload: VisibilityPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    return {"website": set_visibility(app_id, "website", payload.visible)}


@app.get("/api/admin/alerts")
def get_alert_settings(_: str = Depends(require_admin)) -> dict[str, Any]:
    return public_alert_settings()


@app.put("/api/admin/alerts")
def update_alert_settings(
    payload: AlertSettingsPayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    try:
        return save_alert_settings(payload.model_dump())
    except HealthCheckTargetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/admin/alerts/test")
async def test_alert_settings(_: str = Depends(require_admin)) -> dict[str, Any]:
    try:
        return await send_test_alert()
    except HealthCheckTargetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/admin/healthcheck-hosts")
def list_healthcheck_hosts(_: str = Depends(require_admin)) -> dict[str, Any]:
    return extra_hosts_payload()


@app.post("/api/admin/healthcheck-hosts")
def create_healthcheck_host(payload: HostPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    try:
        if payload.previous:
            return rename_extra_host(payload.previous, payload.host)
        return add_extra_host(payload.host)
    except HealthCheckTargetError as extra_exc:
        raise HTTPException(status_code=400, detail=str(extra_exc)) from extra_exc


@app.put("/api/admin/healthcheck-hosts")
def update_healthcheck_host(payload: HostPayload, _: str = Depends(require_admin)) -> dict[str, Any]:
    if not payload.previous:
        raise HTTPException(status_code=400, detail="Previous host is required.")
    try:
        return rename_extra_host(payload.previous, payload.host)
    except HealthCheckTargetError as extra_exc:
        raise HTTPException(status_code=400, detail=str(extra_exc)) from extra_exc


@app.delete("/api/admin/healthcheck-hosts")
def delete_healthcheck_host(host: str, _: str = Depends(require_admin)) -> dict[str, Any]:
    try:
        return remove_extra_host(host)
    except HealthCheckTargetError as extra_exc:
        raise HTTPException(status_code=400, detail=str(extra_exc)) from extra_exc


@app.get("/api/admin/health-history/stats")
def get_health_history_stats(_: str = Depends(require_admin)) -> dict[str, Any]:
    try:
        return health_history_stats()
    except DatabaseBusyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/admin/health-history/purge")
def purge_health_history_endpoint(
    payload: HealthHistoryPurgePayload,
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    if payload.mode == "older_than_days" and payload.days is None:
        raise HTTPException(
            status_code=400,
            detail="days is required when mode is 'older_than_days'.",
        )
    try:
        result = purge_health_history(payload.mode, payload.days, payload.vacuum)
    except DatabaseBusyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"ok": True, **result}


def _safe_unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Could not remove temporary backup file %s", path)


def _analysis_upload_suffix(name: str) -> str:
    lower = name.lower()
    for suffix in ANALYSIS_SUFFIXES:
        if lower.endswith(suffix):
            return suffix
    return ""


@app.post("/api/admin/database/backup")
def download_database_backup(
    save: bool = False,
    _: str = Depends(require_admin),
) -> FileResponse:
    try:
        path = create_database_backup(save=save)
    except DatabaseBusyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (OSError, sqlite3.Error) as exc:
        logger.exception("Database backup failed")
        raise HTTPException(
            status_code=500, detail="Could not create a database backup."
        ) from exc
    filename = path.name if save else (
        f"dashboard-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}.db.gz"
    )
    background = None if save else BackgroundTask(_safe_unlink, path)
    return FileResponse(
        path,
        media_type="application/gzip",
        filename=filename,
        # The payload is already gzip; tell GZipMiddleware not to wrap it again.
        headers={"Content-Encoding": "identity"},
        background=background,
    )


@app.post("/api/admin/database/restore")
async def restore_database_endpoint(
    file: UploadFile | None = File(None),
    filename: str | None = Form(None),
    password: str | None = Form(None),
    username: str = Depends(require_admin),
) -> dict[str, Any]:
    if not password or not password.strip():
        raise HTTPException(
            status_code=400,
            detail="Admin password is required to restore a backup.",
        )
    try:
        password_ok = await asyncio.to_thread(
            verify_admin_password, username, password
        )
    except sqlite3.OperationalError as exc:
        raise HTTPException(
            status_code=503, detail="Database is busy; try again in a moment."
        ) from exc
    if not password_ok:
        raise HTTPException(status_code=403, detail="Invalid admin password.")
    has_upload = file is not None and bool(file.filename)
    has_filename = bool(filename and filename.strip())
    if has_upload == has_filename:
        raise HTTPException(
            status_code=400,
            detail="Provide either a .gz upload or a server-side backup filename.",
        )
    temporary: Path | None = None
    try:
        if has_upload:
            original = Path(file.filename or "").name
            if not original.lower().endswith(".gz"):
                raise HTTPException(
                    status_code=400, detail="Backup upload must be a .gz file."
                )
            handle, temp_name = tempfile.mkstemp(prefix="dashboard-upload-", suffix=".gz")
            temporary = Path(temp_name)
            total = 0
            with os.fdopen(handle, "wb") as writer:
                while True:
                    chunk = await file.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_BACKUP_UPLOAD_BYTES:
                        raise HTTPException(
                            status_code=413, detail="Backup upload is too large."
                        )
                    writer.write(chunk)
            if total == 0:
                raise HTTPException(status_code=400, detail="Uploaded backup is empty.")
            gzip_path = temporary
        else:
            gzip_path = resolve_backup_filename(filename or "")
        return await asyncio.to_thread(restore_database_from_gzip, gzip_path)
    except HTTPException:
        raise
    except RestoreError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except DatabaseBusyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (OSError, sqlite3.Error) as exc:
        logger.exception("Database restore failed")
        raise HTTPException(
            status_code=500, detail="Could not restore the database backup."
        ) from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@app.post("/api/admin/database/analyze")
async def analyze_database_backup_endpoint(
    file: UploadFile | None = File(None),
    filename: str | None = Form(None),
    directory: str | None = Form(None),
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    has_upload = file is not None and bool(file.filename)
    has_filename = bool(filename and filename.strip())
    if has_upload == has_filename:
        raise HTTPException(
            status_code=400,
            detail="Provide either a backup upload or a server-side backup filename.",
        )
    temporary: Path | None = None
    original_name = ""
    try:
        if has_upload:
            original_name = Path(file.filename or "").name
            suffix = _analysis_upload_suffix(original_name)
            if not suffix:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Backup upload must be a .db.gz, .sql.gz, .tar.gz, "
                        ".db, or .sql file."
                    ),
                )
            handle, temp_name = tempfile.mkstemp(
                prefix="dashboard-analyze-upload-", suffix=suffix
            )
            temporary = Path(temp_name)
            total = 0
            with os.fdopen(handle, "wb") as writer:
                while True:
                    chunk = await file.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_BACKUP_UPLOAD_BYTES:
                        raise HTTPException(
                            status_code=413, detail="Backup upload is too large."
                        )
                    writer.write(chunk)
            if total == 0:
                raise HTTPException(status_code=400, detail="Uploaded backup is empty.")
            path = temporary
        else:
            path = resolve_analysis_filename(filename or "", directory)
        result = await asyncio.to_thread(analyze_backup_file, path)
        if original_name:
            result["filename"] = original_name
            result["uploaded"] = True
        return result
    except HTTPException:
        raise
    except BackupAnalysisError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (OSError, sqlite3.Error) as exc:
        logger.exception("Backup analysis failed")
        raise HTTPException(
            status_code=500, detail="Could not analyze the backup file."
        ) from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@app.post("/api/admin/icons")
async def upload_icon(
    file: UploadFile = File(...),
    _: str = Depends(require_admin),
) -> dict[str, Any]:
    filename = Path(file.filename or "").name
    if not SAFE_FILENAME.match(filename) or not filename.lower().endswith((".png", ".svg", ".webp", ".jpg", ".jpeg")):
        raise HTTPException(status_code=400, detail="Icon must be a png, svg, webp, or jpg file.")
    data = await file.read()
    if len(data) > 256 * 1024:
        raise HTTPException(status_code=400, detail="Icon must be 256 KB or smaller.")
    destination = ICON_DIR / filename
    destination.write_bytes(data)
    return {"icon": f"custom:{filename}"}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/icons/{filename}")
def custom_icon(filename: str):
    if not SAFE_FILENAME.match(filename):
        raise HTTPException(status_code=404, detail="Icon not found.")
    path = ICON_DIR / filename
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Icon not found.")
    return FileResponse(path)


@app.get("/")
def index_page():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/admin")
def admin_page():
    return FileResponse(FRONTEND_DIR / "admin.html")


@app.get("/admin.html")
def admin_html():
    return FileResponse(FRONTEND_DIR / "admin.html")


@app.get("/manifest.json")
def manifest_file():
    return FileResponse(FRONTEND_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(FRONTEND_DIR / "sw.js", media_type="text/javascript")


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.exception_handler(HTTPException)
async def http_error_handler(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    messages = []
    for error in exc.errors():
        loc = ".".join(str(part) for part in error.get("loc", []) if part != "body")
        messages.append(f"{loc}: {error.get('msg', 'Invalid value')}" if loc else error.get("msg", "Invalid value"))
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages) or "Invalid request."})
