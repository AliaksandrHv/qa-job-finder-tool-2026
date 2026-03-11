import sqlite3

from app.models import JobRecord
from app.storage import load_all_jobs, save_jobs


def test_storage_preserves_existing_applied_status(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    original_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/1",
        status="Applied",
    )
    refreshed_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/1",
        status="New",
    )

    save_jobs([original_job], db_path)
    save_jobs([refreshed_job], db_path)

    with sqlite3.connect(db_path) as connection:
        status = connection.execute("SELECT status FROM jobs").fetchone()[0]

    assert status == "Applied"


def test_storage_preserves_existing_notes(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    original_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/1",
        notes="User review note",
    )
    refreshed_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/1",
        notes="",
    )

    save_jobs([original_job], db_path)
    save_jobs([refreshed_job], db_path)

    with sqlite3.connect(db_path) as connection:
        notes = connection.execute("SELECT notes FROM jobs").fetchone()[0]

    assert notes == "User review note"


def test_storage_persists_board_name(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    job = JobRecord(
        source="greenhouse",
        source_type="ats",
        board_name="roblox",
        company="Roblox",
        title="QA Engineer",
        job_url="https://example.com/job/2",
    )

    save_jobs([job], db_path)

    with sqlite3.connect(db_path) as connection:
        board_name = connection.execute("SELECT board_name FROM jobs").fetchone()[0]

    assert board_name == "roblox"


def test_load_all_jobs_returns_stored_jobs(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    original_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        board_name="roblox",
        company="Roblox",
        title="QA Engineer",
        job_url="https://example.com/job/3",
        fit_lane="manual_qa",
        resume_variant="manual_qa",
        status="Saved",
        score=42,
        score_summary="title=26; keywords=7",
        score_reasons=["title_high_match (+26)"],
        tailored_bullets=["Manual QA bullet"],
        notes="Track later",
        status_updated_at="2026-03-10T10:00:00+00:00",
    )

    save_jobs([original_job], db_path)
    loaded_jobs = load_all_jobs(db_path)

    assert len(loaded_jobs) == 1
    assert loaded_jobs[0].company == "Roblox"
    assert loaded_jobs[0].board_name == "roblox"
    assert loaded_jobs[0].status == "Saved"
    assert loaded_jobs[0].status_updated_at == "2026-03-10T10:00:00+00:00"
    assert loaded_jobs[0].score_reasons == ["title_high_match (+26)"]
    assert loaded_jobs[0].tailored_bullets == ["Manual QA bullet"]


def test_status_updated_at_changes_when_status_changes(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    original_timestamp = "2026-03-10T10:00:00+00:00"
    original_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/4",
        status="Saved",
        status_updated_at=original_timestamp,
    )
    refreshed_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/4",
        status="Applied",
    )

    save_jobs([original_job], db_path)
    save_jobs([refreshed_job], db_path)
    loaded_jobs = load_all_jobs(db_path)

    assert len(loaded_jobs) == 1
    assert loaded_jobs[0].status == "Applied"
    assert loaded_jobs[0].status_updated_at
    assert loaded_jobs[0].status_updated_at != original_timestamp


def test_status_updated_at_is_preserved_when_status_does_not_change(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    original_timestamp = "2026-03-10T10:00:00+00:00"
    original_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/5",
        status="Applied",
        status_updated_at=original_timestamp,
    )
    refreshed_job = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/5",
        status="Applied",
    )

    save_jobs([original_job], db_path)
    save_jobs([refreshed_job], db_path)
    loaded_jobs = load_all_jobs(db_path)

    assert len(loaded_jobs) == 1
    assert loaded_jobs[0].status == "Applied"
    assert loaded_jobs[0].status_updated_at == original_timestamp
