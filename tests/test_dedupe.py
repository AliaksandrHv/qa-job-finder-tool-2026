from app.dedupe import dedupe_jobs
from app.models import JobRecord


def test_dedupe_by_url_prefers_longer_description() -> None:
    first = JobRecord(
        source="manual_linkedin",
        source_type="manual",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/1",
        description="short",
    )
    second = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        job_url="https://example.com/job/1",
        description="this description is much longer",
    )

    result = dedupe_jobs([first, second])

    assert len(result) == 1
    assert result[0].description == "this description is much longer"


def test_dedupe_by_company_and_title_fallback() -> None:
    first = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        description="short",
    )
    second = JobRecord(
        source="lever",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        description="longer description for the same job",
    )

    result = dedupe_jobs([first, second])

    assert len(result) == 1
    assert result[0].description == "longer description for the same job"


def test_dedupe_by_company_title_location_key() -> None:
    first = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        location="Remote",
        description="short",
    )
    second = JobRecord(
        source="lever",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        location="Remote",
        description="longer description for same location role",
    )

    result = dedupe_jobs([first, second])

    assert len(result) == 1
    assert result[0].description == "longer description for same location role"


def test_dedupe_prefers_apply_url_when_descriptions_tie() -> None:
    first = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        location="Remote",
        description="same length text",
    )
    second = JobRecord(
        source="lever",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        location="Remote",
        description="same length text",
        apply_url="https://example.com/apply",
    )

    result = dedupe_jobs([first, second])

    assert len(result) == 1
    assert result[0].apply_url == "https://example.com/apply"


def test_dedupe_prefers_more_complete_record_when_other_signals_tie() -> None:
    first = JobRecord(
        source="greenhouse",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        description="same length",
    )
    second = JobRecord(
        source="lever",
        source_type="ats",
        company="Example",
        title="QA Engineer",
        location="San Francisco, CA",
        description="same length",
    )

    result = dedupe_jobs([first, second])

    assert len(result) == 1
    assert result[0].location == "San Francisco, CA"
