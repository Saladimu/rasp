import gzip
import io
import os
import re
import shutil
import sqlite3
import tarfile
import tempfile
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterator
from urllib.parse import quote
from zoneinfo import ZoneInfo

from .config import BACKUP_DIR, DATA_DIR, DB_PATH, settings

SQLITE_HEADER = b"SQLite format 3\x00"
BACKUP_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}\.db\.gz$")
ANALYSIS_NAME_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,180}\.(?:db\.gz|sql\.gz|tar\.gz|db|sql)$",
    re.IGNORECASE,
)
ANALYSIS_SUFFIXES = (".db.gz", ".sql.gz", ".tar.gz", ".db", ".sql")
REQUIRED_TABLES = {"admin_users", "apps", "health_history"}
MAX_BACKUP_UPLOAD_BYTES = 256 * 1024 * 1024
MAX_RESTORE_DB_BYTES = 2 * 1024 * 1024 * 1024
MAX_ANALYSIS_EXPANDED_BYTES = 512 * 1024 * 1024
MAX_ANALYSIS_TAR_MEMBERS = 200
MAX_ANALYSIS_NESTED_FILES = 5
MAX_ANALYSIS_SQL_SCAN_BYTES = 256 * 1024 * 1024
COPY_CHUNK_BYTES = 1024 * 1024
INSERT_RE = re.compile(
    r"INSERT\s+(?:OR\s+\w+\s+)?INTO\s+[\"`\[]?([A-Za-z0-9_]+)", re.IGNORECASE
)
CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`\[]?([A-Za-z0-9_]+)",
    re.IGNORECASE,
)

_maintenance_lock = threading.RLock()


class DatabaseBusyError(RuntimeError):
    """Raised when SQLite cannot acquire the lock needed for a maintenance task."""


class RestoreError(ValueError):
    """Raised when an uploaded or stored backup cannot be restored safely."""


class BackupAnalysisError(ValueError):
    """Raised when a backup cannot be inspected read-only."""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def db_session() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS admin_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                username TEXT NOT NULL,
                pin_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS apps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                url TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT 'layout-grid',
                health_url TEXT NOT NULL DEFAULT '',
                health_method TEXT NOT NULL DEFAULT 'http',
                health_port INTEGER,
                monitoring_enabled INTEGER NOT NULL DEFAULT 1,
                display_order INTEGER NOT NULL DEFAULT 0,
                kind TEXT NOT NULL DEFAULT 'application',
                visible INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS login_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ip TEXT NOT NULL,
                attempted_at TEXT NOT NULL DEFAULT (datetime('now')),
                success INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS health_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                latency_ms INTEGER,
                checked_at TEXT NOT NULL,
                message TEXT NOT NULL DEFAULT '',
                FOREIGN KEY(app_id) REFERENCES apps(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS system_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                captured_at TEXT NOT NULL,
                cpu_pct REAL,
                ram_pct REAL,
                swap_pct REAL,
                disk_pct REAL,
                temp_c REAL
            );

            CREATE TABLE IF NOT EXISTS alert_state (
                app_id INTEGER PRIMARY KEY,
                consecutive_fails INTEGER NOT NULL DEFAULT 0,
                last_status TEXT NOT NULL DEFAULT '',
                last_event TEXT NOT NULL DEFAULT '',
                pending INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY(app_id) REFERENCES apps(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS run_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                command TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                target_date TEXT NOT NULL,
                target_time TEXT NOT NULL,
                recurring INTEGER NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1,
                last_sent_slot TEXT,
                recipient TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS telegram_recipients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                chat_id TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_login_attempts_ip_time
                ON login_attempts(ip, attempted_at);
            CREATE INDEX IF NOT EXISTS idx_health_history_app_time
                ON health_history(app_id, checked_at);
            CREATE INDEX IF NOT EXISTS idx_system_metrics_time
                ON system_metrics(captured_at);
            CREATE INDEX IF NOT EXISTS idx_reminders_active_schedule
                ON reminders(active, target_date, target_time);
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(apps)").fetchall()}
        if "kind" not in columns:
            conn.execute("ALTER TABLE apps ADD COLUMN kind TEXT NOT NULL DEFAULT 'application'")
        if "visible" not in columns:
            conn.execute("ALTER TABLE apps ADD COLUMN visible INTEGER NOT NULL DEFAULT 1")
        metric_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(system_metrics)").fetchall()
        }
        if "swap_pct" not in metric_columns:
            conn.execute("ALTER TABLE system_metrics ADD COLUMN swap_pct REAL")
        reminder_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(reminders)").fetchall()
        }
        if "recipient" not in reminder_columns:
            conn.execute("ALTER TABLE reminders ADD COLUMN recipient TEXT")
        user_columns = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "note" not in user_columns:
            conn.execute("ALTER TABLE users ADD COLUMN note TEXT DEFAULT ''")
        if "description" not in user_columns:
            conn.execute("ALTER TABLE users ADD COLUMN description TEXT DEFAULT ''")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_apps_kind_order ON apps(kind, display_order, id)"
        )


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def format_size(size_bytes: int) -> str:
    value = float(max(size_bytes, 0))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{int(value)} B" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return f"{int(size_bytes)} B"


def health_history_timeline(days: int = 7) -> list[dict[str, Any]]:
    days = max(1, min(int(days), 30))
    now = datetime.now(timezone.utc)
    start_day = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    cutoff = start_day.strftime("%Y-%m-%dT%H:%M:%SZ")
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT substr(checked_at, 1, 10) AS day,
                   SUM(CASE WHEN status = 'online' THEN 1 ELSE 0 END) AS online,
                   SUM(CASE WHEN status = 'offline' THEN 1 ELSE 0 END) AS offline,
                   SUM(CASE WHEN status NOT IN ('online', 'offline') THEN 1 ELSE 0 END) AS unknown
            FROM health_history
            WHERE checked_at >= ?
            GROUP BY day
            ORDER BY day ASC
            """,
            (cutoff,),
        ).fetchall()
    by_day = {row["day"]: row for row in rows}
    timeline = []
    for offset in range(days):
        key = (start_day + timedelta(days=offset)).date().isoformat()
        row = by_day.get(key)
        timeline.append(
            {
                "day": key,
                "online": int(row["online"]) if row else 0,
                "offline": int(row["offline"]) if row else 0,
                "unknown": int(row["unknown"]) if row else 0,
            }
        )
    return timeline


def health_history_stats() -> dict[str, Any]:
    try:
        size = DB_PATH.stat().st_size
    except OSError:
        size = 0
    try:
        with db_session() as conn:
            count = conn.execute("SELECT COUNT(*) FROM health_history").fetchone()[0]
        timeline = health_history_timeline(7)
    except sqlite3.OperationalError as exc:
        raise DatabaseBusyError("Database is busy; try again in a moment.") from exc
    return {
        "db_size_bytes": size,
        "db_size_formatted": format_size(size),
        "health_history_count": int(count),
        "health_history_timeline": timeline,
        "backups": list_backups(),
        "analyze_backups": list_analyzable_backups(),
        "backup_dir": str(BACKUP_DIR),
    }


def list_backups(limit: int = 25) -> list[dict[str, Any]]:
    try:
        entries = [
            path
            for path in BACKUP_DIR.iterdir()
            if path.is_file()
            and not path.name.startswith(".")
            and BACKUP_NAME_RE.match(path.name)
        ]
    except OSError:
        return []
    entries_with_time: list[tuple[float, Path]] = []
    for path in entries:
        try:
            entries_with_time.append((path.stat().st_mtime, path))
        except OSError:
            continue
    entries_with_time.sort(key=lambda item: item[0], reverse=True)
    backups = []
    for mtime, path in entries_with_time[:limit]:
        try:
            info = path.stat()
        except OSError:
            continue
        backups.append(
            {
                "filename": path.name,
                "size_bytes": int(info.st_size),
                "size_formatted": format_size(info.st_size),
                "created_at": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
            }
        )
    return backups


def _unique_backup_path(name: str) -> Path:
    candidate = BACKUP_DIR / name
    if not candidate.exists():
        return candidate
    stem = name[: -len(".db.gz")]
    index = 1
    while True:
        candidate = BACKUP_DIR / f"{stem}-{index}.db.gz"
        if not candidate.exists():
            return candidate
        index += 1


def _snapshot_database(destination: Path) -> None:
    source = sqlite3.connect(DB_PATH, timeout=30)
    try:
        source.execute("PRAGMA busy_timeout = 30000")
        target = sqlite3.connect(destination, timeout=30)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def _gzip_file(source: Path, destination: Path) -> None:
    with source.open("rb") as reader, gzip.open(destination, "wb", compresslevel=6) as writer:
        shutil.copyfileobj(reader, writer, length=COPY_CHUNK_BYTES)


def create_database_backup(save: bool = False) -> Path:
    """Create a gzip-compressed snapshot of the live database.

    The snapshot uses SQLite's online backup API so concurrent writes cannot
    produce a torn copy. When ``save`` is true the archive is kept in
    ``BACKUP_DIR``; otherwise it is written to a temporary file that the caller
    must delete.
    """
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    handle, temporary = tempfile.mkstemp(
        prefix=".dashboard-backup-", suffix=".db.gz", dir=BACKUP_DIR
    )
    os.close(handle)
    destination = Path(temporary)
    snapshot_handle, snapshot_name = tempfile.mkstemp(
        prefix="dashboard-snapshot-", suffix=".db"
    )
    os.close(snapshot_handle)
    snapshot = Path(snapshot_name)
    try:
        with _maintenance_lock:
            _snapshot_database(snapshot)
            _gzip_file(snapshot, destination)
        if save:
            final_path = _unique_backup_path(f"dashboard-{timestamp}.db.gz")
            os.replace(destination, final_path)
            return final_path
    except sqlite3.OperationalError as exc:
        destination.unlink(missing_ok=True)
        raise DatabaseBusyError("Database is busy; try again in a moment.") from exc
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        snapshot.unlink(missing_ok=True)
    return destination


def resolve_backup_filename(filename: str) -> Path:
    name = str(filename or "")
    if not name or Path(name).name != name or not BACKUP_NAME_RE.match(name):
        raise RestoreError("Invalid backup filename.")
    path = BACKUP_DIR / name
    if not path.is_file():
        raise RestoreError("Backup not found.")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise RestoreError("Backup could not be read.") from exc
    if size > MAX_BACKUP_UPLOAD_BYTES:
        raise RestoreError("Backup is too large.")
    return path


def _analysis_kind(name: str) -> str | None:
    lower = str(name or "").lower()
    if lower.endswith(".tar.gz"):
        return "tar"
    if lower.endswith(".db.gz") or lower.endswith(".db"):
        return "sqlite"
    if lower.endswith(".sql.gz") or lower.endswith(".sql"):
        return "sql"
    return None


def _display_text(value: Any) -> str:
    # tarfile decodes non-UTF-8 member names with surrogate escapes, which JSON
    # cannot encode; replace them so the response stays serializable.
    return str(value).encode("utf-8", "replace").decode("utf-8")


def _is_analyzable_name(name: str) -> bool:
    return bool(ANALYSIS_NAME_RE.match(str(name or "")))


def _analysis_directories() -> list[Path]:
    directories: list[Path] = []
    candidates = (
        BACKUP_DIR,
        DATA_DIR / "backups",
        Path("/backups"),
        Path("/home/pi/backups"),
    )
    for candidate in candidates:
        try:
            resolved = candidate.expanduser().resolve()
        except OSError:
            continue
        if resolved not in directories and resolved.is_dir():
            directories.append(resolved)
    return directories


def _analysis_directory(directory: str | None) -> Path:
    if not directory or not str(directory).strip():
        return BACKUP_DIR.resolve()
    try:
        requested = Path(str(directory)).expanduser().resolve()
    except OSError as exc:
        raise BackupAnalysisError("Invalid backup directory.") from exc
    if requested not in _analysis_directories():
        raise BackupAnalysisError("Backup directory is not allowed.")
    return requested


def list_analyzable_backups(limit: int = 100) -> list[dict[str, Any]]:
    entries: list[tuple[float, Path]] = []
    seen: set[Path] = set()
    live_database = DB_PATH.resolve()
    for directory in _analysis_directories():
        try:
            children = list(directory.iterdir())
        except OSError:
            continue
        for path in children:
            try:
                if not path.is_file() or path.name.startswith("."):
                    continue
                resolved = path.resolve()
                if resolved in seen or not _is_analyzable_name(path.name):
                    continue
                if resolved == live_database:
                    continue
                info = path.stat()
            except OSError:
                continue
            seen.add(resolved)
            entries.append((info.st_mtime, path))
    entries.sort(key=lambda item: item[0], reverse=True)
    backups: list[dict[str, Any]] = []
    for mtime, path in entries[:limit]:
        try:
            info = path.stat()
        except OSError:
            continue
        backups.append(
            {
                "filename": path.name,
                "directory": str(path.parent),
                "size_bytes": int(info.st_size),
                "size_formatted": format_size(info.st_size),
                "kind": _analysis_kind(path.name),
                "created_at": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
            }
        )
    return backups


def resolve_analysis_filename(filename: str, directory: str | None = None) -> Path:
    name = str(filename or "")
    if not name or Path(name).name != name or not _is_analyzable_name(name):
        raise BackupAnalysisError("Invalid backup filename.")
    base = _analysis_directory(directory)
    path = base / name
    if not path.is_file():
        raise BackupAnalysisError("Backup not found.")
    try:
        if path.resolve() == DB_PATH.resolve():
            raise BackupAnalysisError("Choose a backup copy, not the live dashboard.db.")
        size = path.stat().st_size
    except OSError as exc:
        raise BackupAnalysisError("Backup could not be read.") from exc
    if size > MAX_BACKUP_UPLOAD_BYTES:
        raise BackupAnalysisError("Backup is too large to analyze.")
    if size == 0:
        raise BackupAnalysisError("Backup file is empty.")
    return path


def _decompress_gzip_for_analysis(source: Path, destination: Path) -> None:
    total = 0
    try:
        with gzip.open(source, "rb") as reader, destination.open("wb") as writer:
            while True:
                chunk = reader.read(COPY_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ANALYSIS_EXPANDED_BYTES:
                    raise BackupAnalysisError(
                        "Backup expands beyond the analysis size limit."
                    )
                writer.write(chunk)
    except (gzip.BadGzipFile, EOFError, OSError) as exc:
        raise BackupAnalysisError("File is not a valid gzip archive.") from exc
    if total == 0:
        raise BackupAnalysisError("Backup archive is empty.")


def _analysis_timezone(conn: sqlite3.Connection) -> ZoneInfo:
    """Resolve the timezone used to bucket health rows into calendar dates."""
    name = ""
    try:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = 'timezone'"
        ).fetchone()
        if row and str(row[0]).strip():
            name = str(row[0]).strip()
    except sqlite3.Error:
        pass
    if not name:
        name = str(settings.alert_timezone or "Asia/Jakarta").strip() or "Asia/Jakarta"
    try:
        return ZoneInfo(name)
    except Exception:
        try:
            return ZoneInfo("Asia/Jakarta")
        except Exception:
            return timezone.utc


def _local_date(value: Any, tz: Any) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return text[:10] or None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    try:
        return parsed.astimezone(tz).date().isoformat()
    except (ValueError, OverflowError):
        return text[:10] or None


def _empty_date_bucket() -> dict[str, Any]:
    return {
        "total_rows": 0,
        "status_counts": {"online": 0, "offline": 0, "unknown": 0},
        "latency_sum": 0.0,
        "latency_count": 0,
        "latency_min": None,
        "latency_max": None,
    }


def _health_history_summary(conn: sqlite3.Connection) -> dict[str, Any] | None:
    tables = {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    if "health_history" not in tables:
        return None
    columns = {str(row[1]) for row in conn.execute('PRAGMA table_info("health_history")')}
    tz = _analysis_timezone(conn)
    overall = _empty_date_bucket()
    by_date: dict[str, dict[str, Any]] = {}
    first_ts: str | None = None
    last_ts: str | None = None
    checked_expr = '"checked_at"' if "checked_at" in columns else "NULL"
    status_expr = '"status"' if "status" in columns else "NULL"
    latency_expr = '"latency_ms"' if "latency_ms" in columns else "NULL"
    try:
        cursor = conn.execute(
            f'SELECT {checked_expr}, {status_expr}, {latency_expr} FROM "health_history"'
        )
    except sqlite3.Error:
        try:
            rows = int(conn.execute('SELECT COUNT(*) FROM "health_history"').fetchone()[0])
        except sqlite3.Error:
            return None
        cursor = None
        overall["total_rows"] = rows
    if cursor is not None:
        for checked_at, status, latency in cursor:
            overall["total_rows"] += 1
            status_key = str(status or "unknown").strip().lower()
            if status_key not in overall["status_counts"]:
                status_key = "unknown"
            overall["status_counts"][status_key] += 1
            latency_value: int | None = None
            if latency is not None:
                try:
                    latency_value = int(latency)
                except (TypeError, ValueError):
                    latency_value = None
            timestamp = str(checked_at).strip() if checked_at else ""
            if timestamp:
                if first_ts is None or timestamp < first_ts:
                    first_ts = timestamp
                if last_ts is None or timestamp > last_ts:
                    last_ts = timestamp
            day = _local_date(timestamp, tz)
            bucket = by_date.get(day) if day else None
            if day and bucket is None:
                bucket = _empty_date_bucket()
                by_date[day] = bucket
            for target in (overall, bucket):
                if target is None:
                    continue
                if latency_value is not None:
                    target["latency_sum"] += latency_value
                    target["latency_count"] += 1
                    if target["latency_min"] is None or latency_value < target["latency_min"]:
                        target["latency_min"] = latency_value
                    if target["latency_max"] is None or latency_value > target["latency_max"]:
                        target["latency_max"] = latency_value
            if bucket is not None:
                bucket["total_rows"] += 1
                bucket["status_counts"][status_key] += 1

    def _latency(bucket: dict[str, Any]) -> dict[str, Any]:
        count = int(bucket["latency_count"])
        return {
            "avg": round(bucket["latency_sum"] / count, 2) if count else None,
            "min": bucket["latency_min"],
            "max": bucket["latency_max"],
        }

    available_dates = sorted(by_date.keys(), reverse=True)
    by_date_out = {
        day: {
            "total_rows": by_date[day]["total_rows"],
            "status_counts": dict(by_date[day]["status_counts"]),
            "latency_ms": _latency(by_date[day]),
        }
        for day in available_dates
    }
    return {
        "rows": overall["total_rows"],
        "total_rows": overall["total_rows"],
        "first_checked_at": first_ts,
        "last_checked_at": last_ts,
        "date_min": _local_date(first_ts, tz),
        "date_max": _local_date(last_ts, tz),
        "status_counts": dict(overall["status_counts"]),
        "latency_ms": _latency(overall),
        "available_dates": available_dates,
        "by_date": by_date_out,
        "timezone": getattr(tz, "key", "UTC"),
    }


def _analyze_sqlite_file(path: Path) -> dict[str, Any]:
    try:
        size = path.stat().st_size
        with path.open("rb") as handle:
            header = handle.read(len(SQLITE_HEADER))
    except OSError as exc:
        raise BackupAnalysisError("Backup database could not be read.") from exc
    if header != SQLITE_HEADER:
        raise BackupAnalysisError("File does not contain a SQLite database.")
    conn: sqlite3.Connection | None = None
    health: dict[str, Any] | None = None
    try:
        conn = sqlite3.connect(
            f"file:{quote(str(path))}?mode=ro", uri=True, timeout=10
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        result = conn.execute("PRAGMA integrity_check").fetchone()
        integrity = str(result[0]) if result else "failed"
        if integrity.lower() != "ok":
            integrity = f"failed: {integrity}"
        names = [
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        tables: list[dict[str, Any]] = []
        for name in names:
            quoted = name.replace('"', '""')
            try:
                count: int | None = int(
                    conn.execute(f'SELECT COUNT(*) FROM "{quoted}"').fetchone()[0]
                )
            except sqlite3.Error:
                count = None
            tables.append({"name": name, "rows": count})
        tables.sort(
            key=lambda item: (
                item["rows"] is None,
                -(item["rows"] or 0),
                item["name"],
            )
        )
        health = _health_history_summary(conn)
    except sqlite3.Error as exc:
        raise BackupAnalysisError("Backup is not a readable SQLite database.") from exc
    finally:
        if conn is not None:
            conn.close()
    return {
        "kind": "sqlite",
        "db_size_bytes": int(size),
        "db_size_formatted": format_size(int(size)),
        "integrity": integrity,
        "table_count": len(tables),
        "tables": tables,
        "health_history": health,
        "is_dashboard_database": REQUIRED_TABLES.issubset(set(names)),
    }


def _analyze_sqlite(source: Path, tempdir: Path, *, compressed: bool) -> dict[str, Any]:
    if not compressed:
        return _analyze_sqlite_file(source)
    staged = tempdir / f"nested-{uuid.uuid4().hex}.db"
    try:
        _decompress_gzip_for_analysis(source, staged)
        return _analyze_sqlite_file(staged)
    finally:
        staged.unlink(missing_ok=True)


def _summarize_sql_stream(stream: Any) -> dict[str, Any]:
    statements = 0
    inserts = 0
    insert_tables: dict[str, int] = {}
    created_tables: list[str] = []
    bytes_scanned = 0
    truncated = False
    for line in stream:
        bytes_scanned += len(line)
        if bytes_scanned > MAX_ANALYSIS_SQL_SCAN_BYTES:
            truncated = True
            break
        statements += line.count(";")
        for name in INSERT_RE.findall(line):
            inserts += 1
            insert_tables[name] = insert_tables.get(name, 0) + 1
        for name in CREATE_TABLE_RE.findall(line):
            if name not in created_tables:
                created_tables.append(name)
    if bytes_scanned == 0:
        raise BackupAnalysisError("SQL backup is empty.")
    return {
        "statements": statements,
        "inserts": inserts,
        "insert_tables": dict(sorted(insert_tables.items())),
        "created_tables": created_tables,
        "bytes_scanned": bytes_scanned,
        "truncated": truncated,
    }


def _analyze_sql(source: Path, *, compressed: bool) -> dict[str, Any]:
    try:
        if compressed:
            with gzip.open(source, "rb") as raw:
                with io.TextIOWrapper(raw, encoding="utf-8", errors="replace") as stream:
                    summary = _summarize_sql_stream(stream)
        else:
            with source.open("r", encoding="utf-8", errors="replace") as stream:
                summary = _summarize_sql_stream(stream)
    except (gzip.BadGzipFile, EOFError, OSError) as exc:
        raise BackupAnalysisError("File is not a valid gzip archive.") from exc
    return {"kind": "sql", "compressed": compressed, "sql": summary}


def _safe_tar_member(member: tarfile.TarInfo) -> bool:
    name = str(member.name or "").replace("\\", "/")
    if not name or name.startswith("/") or "\x00" in name:
        return False
    if any(part in {"..", ""} for part in PurePosixPath(name).parts):
        return False
    if member.issym() or member.islnk() or member.isdev() or member.isfifo():
        return False
    return True


def _extract_tar_member(
    archive: tarfile.TarFile, member: tarfile.TarInfo, destination: Path
) -> None:
    source = archive.extractfile(member)
    if source is None:
        raise BackupAnalysisError("Archive member could not be read.")
    total = 0
    try:
        with source, destination.open("wb") as writer:
            while True:
                chunk = source.read(COPY_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ANALYSIS_EXPANDED_BYTES:
                    raise BackupAnalysisError(
                        "Archive member expands beyond the analysis size limit."
                    )
                writer.write(chunk)
    except (tarfile.TarError, OSError) as exc:
        raise BackupAnalysisError("Archive member could not be read.") from exc


def _analyze_tar(source: Path, tempdir: Path) -> dict[str, Any]:
    members_out: list[dict[str, Any]] = []
    member_count = 0
    analyzed = 0
    truncated = False
    try:
        with tarfile.open(source, "r:gz") as archive:
            members = archive.getmembers()
            member_count = len(members)
            for member in members[:MAX_ANALYSIS_TAR_MEMBERS]:
                kind = _analysis_kind(member.name)
                safe = _safe_tar_member(member)
                entry: dict[str, Any] = {
                    "name": _display_text(member.name),
                    "size_bytes": int(member.size),
                    "size_formatted": format_size(int(member.size)),
                    "kind": kind,
                    "safe": safe,
                }
                if kind and safe and member.isfile() and analyzed < MAX_ANALYSIS_NESTED_FILES:
                    analyzed += 1
                    extracted = tempdir / f"member-{uuid.uuid4().hex}.bin"
                    try:
                        _extract_tar_member(archive, member, extracted)
                        if kind == "sqlite":
                            entry["analysis"] = _analyze_sqlite(
                                extracted,
                                tempdir,
                                compressed=member.name.lower().endswith(".gz"),
                            )
                        elif kind == "sql":
                            entry["analysis"] = _analyze_sql(
                                extracted,
                                compressed=member.name.lower().endswith(".gz"),
                            )
                        else:
                            entry["analysis"] = {
                                "kind": "tar",
                                "note": "Nested archives are not expanded.",
                            }
                    except BackupAnalysisError as exc:
                        entry["error"] = str(exc)
                    finally:
                        extracted.unlink(missing_ok=True)
                elif kind and not safe:
                    entry["error"] = "Unsafe archive path; skipped."
                members_out.append(entry)
            if member_count > MAX_ANALYSIS_TAR_MEMBERS:
                truncated = True
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise BackupAnalysisError("File is not a valid .tar.gz archive.") from exc
    return {
        "kind": "tar",
        "member_count": member_count,
        "members": members_out,
        "members_truncated": truncated,
    }


def analyze_backup_file(path: Path) -> dict[str, Any]:
    """Inspect a backup read-only, cleaning every temporary file before returning."""
    kind = _analysis_kind(path.name)
    if not kind:
        raise BackupAnalysisError("Unsupported backup file type.")
    try:
        archive_size = path.stat().st_size
    except OSError as exc:
        raise BackupAnalysisError("Backup could not be read.") from exc
    if archive_size <= 0:
        raise BackupAnalysisError("Backup file is empty.")
    tempdir = Path(tempfile.mkdtemp(prefix="dashboard-analyze-"))
    try:
        if kind == "sqlite":
            analysis = _analyze_sqlite(
                path, tempdir, compressed=path.name.lower().endswith(".gz")
            )
        elif kind == "sql":
            analysis = _analyze_sql(path, compressed=path.name.lower().endswith(".gz"))
        else:
            analysis = _analyze_tar(path, tempdir)
    finally:
        shutil.rmtree(tempdir, ignore_errors=True)
    result = {
        "ok": True,
        "filename": path.name,
        "kind": analysis.get("kind", kind),
        "archive_size_bytes": int(archive_size),
        "archive_size_formatted": format_size(int(archive_size)),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }
    result.update(analysis)
    return result


def _decompress_gzip(source: Path, destination: Path) -> None:
    total = 0
    try:
        with gzip.open(source, "rb") as reader, destination.open("wb") as writer:
            while True:
                chunk = reader.read(COPY_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_RESTORE_DB_BYTES:
                    raise RestoreError("Backup expands beyond the allowed size.")
                writer.write(chunk)
    except (gzip.BadGzipFile, EOFError, OSError) as exc:
        raise RestoreError("File is not a valid gzip archive.") from exc
    if total == 0:
        raise RestoreError("Backup archive is empty.")


def _validate_database(path: Path) -> None:
    try:
        with path.open("rb") as handle:
            header = handle.read(len(SQLITE_HEADER))
    except OSError as exc:
        raise RestoreError("Staged database could not be read.") from exc
    if header != SQLITE_HEADER:
        raise RestoreError("Backup does not contain a SQLite database.")
    try:
        conn = sqlite3.connect(path, timeout=30)
        try:
            conn.execute("PRAGMA query_only = ON")
            result = conn.execute("PRAGMA integrity_check").fetchone()
            if not result or str(result[0]).lower() != "ok":
                raise RestoreError("SQLite integrity check failed.")
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            missing = REQUIRED_TABLES - tables
            if missing:
                raise RestoreError(
                    "Backup is not a dashboard database (missing tables: "
                    + ", ".join(sorted(missing))
                    + ")."
                )
            admins = conn.execute("SELECT COUNT(*) FROM admin_users").fetchone()[0]
            if int(admins) < 1:
                raise RestoreError("Backup contains no admin user; refusing to restore.")
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise RestoreError("Backup is not a readable SQLite database.") from exc


def _replace_live_database(staged: Path) -> None:
    # Swap content through SQLite's backup API instead of replacing files: the
    # live DB is in WAL mode and may have concurrent readers/writers, so moving
    # files under it could leave stale -wal/-shm state behind.
    source = sqlite3.connect(staged, timeout=30)
    try:
        target = sqlite3.connect(DB_PATH, timeout=30)
        try:
            target.execute("PRAGMA busy_timeout = 30000")
            target.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            source.backup(target)
            target.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            target.close()
    finally:
        source.close()


def restore_database_from_gzip(gzip_path: Path) -> dict[str, Any]:
    with _maintenance_lock:
        staged_handle, staged_name = tempfile.mkstemp(
            prefix="dashboard-restore-", suffix=".db"
        )
        os.close(staged_handle)
        staged = Path(staged_name)
        try:
            _decompress_gzip(gzip_path, staged)
            _validate_database(staged)
            safety = create_database_backup(save=True)
            try:
                _replace_live_database(staged)
            except sqlite3.OperationalError as exc:
                raise DatabaseBusyError(
                    "Database is busy; try again in a moment."
                ) from exc
            init_db()
        finally:
            staged.unlink(missing_ok=True)
    result = health_history_stats()
    result["ok"] = True
    result["safety_backup"] = safety.name
    return result


def _vacuum_database() -> bool:
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        try:
            conn.execute("PRAGMA busy_timeout = 10000")
            conn.execute("VACUUM")
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.commit()
        finally:
            conn.close()
        return True
    except sqlite3.Error:
        return False


def purge_health_history(
    mode: str, days: int | None = None, vacuum: bool = True
) -> dict[str, Any]:
    with _maintenance_lock:
        try:
            with db_session() as conn:
                if mode == "all":
                    deleted = conn.execute("DELETE FROM health_history").rowcount
                else:
                    cutoff = (
                        datetime.now(timezone.utc) - timedelta(days=int(days or 0))
                    ).strftime("%Y-%m-%dT%H:%M:%SZ")
                    deleted = conn.execute(
                        "DELETE FROM health_history WHERE checked_at < ?", (cutoff,)
                    ).rowcount
        except sqlite3.OperationalError as exc:
            raise DatabaseBusyError("Database is busy; try again in a moment.") from exc
        vacuumed = _vacuum_database() if vacuum else False
        result = health_history_stats()
        result["deleted"] = int(deleted or 0)
        result["vacuumed"] = vacuumed
        return result
