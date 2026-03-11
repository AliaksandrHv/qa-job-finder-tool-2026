from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


def should_skip_board(
    sqlite_path: str | Path,
    board_name: str,
    board_type: str,
    skip_after_failures: int,
    retry_after_days: int,
    now: datetime | None = None,
) -> bool:
    if skip_after_failures <= 0 or retry_after_days <= 0:
        return False

    record = get_board_health(sqlite_path, board_name, board_type)
    if record is None:
        return False
    if int(record["consecutive_failures"] or 0) < skip_after_failures:
        return False

    last_failure_at = _parse_timestamp(str(record["last_failure_at"] or ""))
    if last_failure_at is None:
        return False

    current_time = now or datetime.now(timezone.utc)
    retry_time = last_failure_at + timedelta(days=retry_after_days)
    return current_time < retry_time


def update_board_success(
    sqlite_path: str | Path,
    board_name: str,
    board_type: str,
    job_count: int,
    now: datetime | None = None,
) -> None:
    timestamp = _timestamp(now)
    with _connect(sqlite_path) as connection:
        _create_table(connection)
        connection.execute(
            """
            INSERT INTO board_health (
                board_name, board_type, last_success_at, last_failure_at,
                consecutive_failures, last_job_count
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(board_name, board_type) DO UPDATE SET
                last_success_at = excluded.last_success_at,
                consecutive_failures = 0,
                last_job_count = excluded.last_job_count
            """,
            (board_name, board_type, timestamp, None, 0, max(job_count, 0)),
        )
        connection.commit()


def update_board_failure(
    sqlite_path: str | Path,
    board_name: str,
    board_type: str,
    now: datetime | None = None,
) -> None:
    timestamp = _timestamp(now)
    with _connect(sqlite_path) as connection:
        _create_table(connection)
        current_record = connection.execute(
            """
            SELECT consecutive_failures, last_job_count
            FROM board_health
            WHERE board_name = ? AND board_type = ?
            """,
            (board_name, board_type),
        ).fetchone()
        next_failures = int(current_record["consecutive_failures"] or 0) + 1 if current_record else 1
        last_job_count = int(current_record["last_job_count"] or 0) if current_record else 0
        connection.execute(
            """
            INSERT INTO board_health (
                board_name, board_type, last_success_at, last_failure_at,
                consecutive_failures, last_job_count
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(board_name, board_type) DO UPDATE SET
                last_failure_at = excluded.last_failure_at,
                consecutive_failures = excluded.consecutive_failures,
                last_job_count = excluded.last_job_count
            """,
            (board_name, board_type, None, timestamp, next_failures, last_job_count),
        )
        connection.commit()


def get_board_health(
    sqlite_path: str | Path,
    board_name: str,
    board_type: str,
) -> sqlite3.Row | None:
    with _connect(sqlite_path) as connection:
        _create_table(connection)
        return connection.execute(
            """
            SELECT board_name, board_type, last_success_at, last_failure_at,
                   consecutive_failures, last_job_count
            FROM board_health
            WHERE board_name = ? AND board_type = ?
            """,
            (board_name, board_type),
        ).fetchone()


def _connect(sqlite_path: str | Path) -> sqlite3.Connection:
    db_path = Path(sqlite_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


def _create_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS board_health (
            board_name TEXT NOT NULL,
            board_type TEXT NOT NULL,
            last_success_at TEXT,
            last_failure_at TEXT,
            consecutive_failures INTEGER NOT NULL DEFAULT 0,
            last_job_count INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (board_name, board_type)
        )
        """
    )


def _timestamp(now: datetime | None) -> str:
    return (now or datetime.now(timezone.utc)).isoformat()


def _parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
