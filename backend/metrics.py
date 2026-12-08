from datetime import datetime, timedelta, timezone
from typing import Any

from .database import db_session

METRICS_RETENTION_DAYS = 7
METRICS_TS_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
METRIC_COLUMNS = ("cpu_pct", "ram_pct", "swap_pct", "disk_pct", "temp_c")
SERIES_KEYS = {
    "cpu_pct": "cpu",
    "ram_pct": "ram",
    "swap_pct": "swap",
    "disk_pct": "disk",
    "temp_c": "temp",
}


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.replace("Z", "+00:00") if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _as_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _row_point(row: Any) -> dict[str, Any] | None:
    captured = _parse_ts(row["captured_at"])
    if captured is None:
        return None
    point: dict[str, Any] = {"t": captured.isoformat()}
    for column, key in SERIES_KEYS.items():
        value = _as_float(row[column])
        point[key] = round(value, 1) if value is not None else None
    return point


def record_metrics(sample: dict[str, Any]) -> None:
    values = [_as_float(sample.get(column)) for column in METRIC_COLUMNS]
    if all(value is None for value in values):
        return
    cutoff = (
        datetime.now(timezone.utc) - timedelta(days=METRICS_RETENTION_DAYS)
    ).strftime(METRICS_TS_FORMAT)
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO system_metrics
                (captured_at, cpu_pct, ram_pct, swap_pct, disk_pct, temp_c)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (datetime.now(timezone.utc).strftime(METRICS_TS_FORMAT), *values),
        )
        conn.execute("DELETE FROM system_metrics WHERE captured_at < ?", (cutoff,))


def metrics_series(hours: int = 24, max_points: int = 96) -> dict[str, Any]:
    hours = max(1, min(int(hours), METRICS_RETENTION_DAYS * 24))
    max_points = max(2, min(int(max_points), 288))
    now = datetime.now(timezone.utc)
    start = now - timedelta(hours=hours)
    cutoff = start.strftime(METRICS_TS_FORMAT)
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT captured_at, cpu_pct, ram_pct, swap_pct, disk_pct, temp_c
            FROM system_metrics
            WHERE captured_at >= ?
            ORDER BY captured_at ASC
            """,
            (cutoff,),
        ).fetchall()

    payload = {
        "hours": hours,
        "start": start.isoformat(),
        "end": now.isoformat(),
        "points": [],
    }
    if not rows:
        return payload

    if len(rows) <= max_points:
        for row in rows:
            point = _row_point(row)
            if point is not None:
                payload["points"].append(point)
        return payload

    span = max((now - start).total_seconds(), 1.0)
    bucket_seconds = span / max_points
    buckets: dict[int, dict[str, list[float]]] = {}
    for row in rows:
        captured = _parse_ts(row["captured_at"])
        if captured is None:
            continue
        index = int((captured - start).total_seconds() / bucket_seconds)
        index = max(0, min(max_points - 1, index))
        bucket = buckets.setdefault(index, {column: [] for column in METRIC_COLUMNS})
        for column in METRIC_COLUMNS:
            value = _as_float(row[column])
            if value is not None:
                bucket[column].append(value)

    for index in sorted(buckets):
        bucket = buckets[index]
        point: dict[str, Any] = {
            "t": (start + timedelta(seconds=(index + 0.5) * bucket_seconds)).isoformat()
        }
        for column, key in SERIES_KEYS.items():
            values = bucket[column]
            point[key] = round(sum(values) / len(values), 1) if values else None
        payload["points"].append(point)
    latest = _row_point(rows[-1])
    if latest is not None:
        if payload["points"]:
            payload["points"][-1] = latest
        else:
            payload["points"].append(latest)
    return payload
