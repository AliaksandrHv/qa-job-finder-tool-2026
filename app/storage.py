from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import JobRecord


def save_jobs(jobs: list[JobRecord], sqlite_path: str | Path) -> None:
    db_path = Path(sqlite_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        _create_table(connection)
        for job in jobs:
            _upsert_job(connection, job)
        connection.commit()


def load_all_jobs(sqlite_path: str | Path) -> list[JobRecord]:
    db_path = Path(sqlite_path)
    if not db_path.exists():
        return []

    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        _create_table(connection)
        rows = connection.execute("SELECT * FROM jobs ORDER BY db_id").fetchall()

    return [_row_to_job(row) for row in rows]


def _create_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            db_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT,
            source TEXT NOT NULL,
            source_type TEXT NOT NULL,
            board_name TEXT,
            company TEXT,
            title TEXT,
            location TEXT,
            description TEXT,
            job_url TEXT,
            apply_url TEXT,
            posted_at TEXT,
            employment_type TEXT,
            notes TEXT,
            score INTEGER NOT NULL DEFAULT 0,
            score_summary TEXT,
            score_reasons TEXT,
            fit_lane TEXT,
            resume_variant TEXT,
            tailored_bullets TEXT,
            intro_paragraph TEXT,
            status TEXT NOT NULL DEFAULT 'New',
            status_updated_at TEXT,
            should_skip INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    _ensure_columns(connection)


def _upsert_job(connection: sqlite3.Connection, job: JobRecord) -> None:
    existing_row = _find_existing_row(connection, job)
    existing_id = int(existing_row["db_id"]) if existing_row else None
    job = _merge_preserved_fields(job, existing_row)
    _set_status_updated_at(job, existing_row)
    payload = (
        job.id,
        job.source,
        job.source_type,
        job.board_name,
        job.company,
        job.title,
        job.location,
        job.description,
        job.job_url,
        job.apply_url,
        job.posted_at,
        job.employment_type,
        job.notes,
        job.score,
        job.score_summary,
        json.dumps(job.score_reasons),
        job.fit_lane,
        job.resume_variant,
        json.dumps(job.tailored_bullets),
        job.intro_paragraph,
        job.status,
        job.status_updated_at,
        int(job.should_skip),
    )

    if existing_id is None:
        connection.execute(
            """
            INSERT INTO jobs (
                job_id, source, source_type, board_name, company, title, location, description,
                job_url, apply_url, posted_at, employment_type, notes, score, score_summary, score_reasons,
                fit_lane, resume_variant, tailored_bullets, intro_paragraph, status, status_updated_at, should_skip
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            payload,
        )
        return

    connection.execute(
        """
        UPDATE jobs
        SET job_id = ?, source = ?, source_type = ?, board_name = ?, company = ?, title = ?, location = ?,
            description = ?, job_url = ?, apply_url = ?, posted_at = ?, employment_type = ?,
            notes = ?, score = ?, score_summary = ?, score_reasons = ?, fit_lane = ?, resume_variant = ?,
            tailored_bullets = ?, intro_paragraph = ?, status = ?, status_updated_at = ?, should_skip = ?
        WHERE db_id = ?
        """,
        (*payload, existing_id),
    )


def _find_existing_row(connection: sqlite3.Connection, job: JobRecord) -> sqlite3.Row | None:
    selected_columns = "db_id, status, notes, status_updated_at"

    if job.job_url:
        row = connection.execute(
            f"SELECT {selected_columns} FROM jobs WHERE job_url = ?",
            (job.job_url,),
        ).fetchone()
        if row:
            return row

    return connection.execute(
        f"SELECT {selected_columns} FROM jobs WHERE source = ? AND company = ? AND title = ?",
        (job.source, job.company, job.title),
    ).fetchone()


def _ensure_columns(connection: sqlite3.Connection) -> None:
    existing_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(jobs)").fetchall()
    }
    if "fit_lane" not in existing_columns:
        connection.execute("ALTER TABLE jobs ADD COLUMN fit_lane TEXT")
    if "notes" not in existing_columns:
        connection.execute("ALTER TABLE jobs ADD COLUMN notes TEXT")
    if "score_summary" not in existing_columns:
        connection.execute("ALTER TABLE jobs ADD COLUMN score_summary TEXT")
    if "board_name" not in existing_columns:
        connection.execute("ALTER TABLE jobs ADD COLUMN board_name TEXT")
    if "status_updated_at" not in existing_columns:
        connection.execute("ALTER TABLE jobs ADD COLUMN status_updated_at TEXT")


def _merge_preserved_fields(
    job: JobRecord,
    existing_row: sqlite3.Row | None,
) -> JobRecord:
    if existing_row is None:
        return job

    existing_status = (existing_row["status"] or "").strip()
    incoming_status = (job.status or "").strip()
    if existing_status and incoming_status in {"", "New"}:
        job.status = existing_status

    existing_notes = (existing_row["notes"] or "").strip()
    if existing_notes and not job.notes.strip():
        job.notes = existing_notes

    return job


def _set_status_updated_at(
    job: JobRecord,
    existing_row: sqlite3.Row | None,
) -> None:
    if existing_row is None:
        job.status_updated_at = job.status_updated_at.strip()
        return

    existing_status = _normalize_status(existing_row["status"])
    incoming_status = _normalize_status(job.status)
    existing_status_updated_at = (existing_row["status_updated_at"] or "").strip()

    if incoming_status != existing_status:
        job.status_updated_at = _utc_timestamp()
        return

    job.status_updated_at = existing_status_updated_at or job.status_updated_at.strip()


def _row_to_job(row: sqlite3.Row) -> JobRecord:
    return JobRecord(
        id=str(row["job_id"] or ""),
        source=str(row["source"] or ""),
        source_type=str(row["source_type"] or ""),
        board_name=str(row["board_name"] or ""),
        company=str(row["company"] or ""),
        title=str(row["title"] or ""),
        location=str(row["location"] or ""),
        description=str(row["description"] or ""),
        job_url=str(row["job_url"] or ""),
        apply_url=str(row["apply_url"] or ""),
        posted_at=str(row["posted_at"] or ""),
        employment_type=str(row["employment_type"] or ""),
        notes=str(row["notes"] or ""),
        score=int(row["score"] or 0),
        score_summary=str(row["score_summary"] or ""),
        score_reasons=_load_json_list(row["score_reasons"]),
        fit_lane=str(row["fit_lane"] or ""),
        resume_variant=str(row["resume_variant"] or ""),
        tailored_bullets=_load_json_list(row["tailored_bullets"]),
        intro_paragraph=str(row["intro_paragraph"] or ""),
        status=str(row["status"] or "New"),
        status_updated_at=str(row["status_updated_at"] or ""),
        should_skip=bool(row["should_skip"]),
    )


def _load_json_list(raw_value: str | None) -> list[str]:
    if not raw_value:
        return []
    try:
        value = json.loads(raw_value)
    except json.JSONDecodeError:
        return []
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def _normalize_status(value: str | None) -> str:
    normalized = (value or "New").strip()
    return (normalized or "New").lower()


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()
