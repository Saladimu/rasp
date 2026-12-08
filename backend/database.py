import gzip
import os
import re
import shutil
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import BACKUP_DIR, DB_PATH

SQLITE_HEADER = b"SQLite format 3\x00"
BACKUP_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}\.db\.gz$")
REQUIRED_TABLES = {"admin_users", "apps", "health_history"}
MAX_BACKUP_UPLOAD_BYTES = 256 * 1024 * 1024
MAX_RESTORE_DB_BYTES = 2 * 1024 * 1024 * 1024
COPY_CHUNK_BYTES = 1024 * 1024

_maintenance_lock = threading.RLock()


class DatabaseBusyError(RuntimeError):
    """Raised when SQLite cannot acquire the lock needed for a maintenance task."""


class RestoreError(ValueError):
    """Raised when an uploaded or stored backup cannot be restored safely."""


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
