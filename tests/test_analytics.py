import csv

from app.analytics import (
    summarize_applications_by_board,
    summarize_applications_by_company,
    summarize_applications_by_fit_lane,
    summarize_conversion_rates,
    summarize_status_counts,
)
from app.exporters import export_application_history_to_csv
from app.models import JobRecord


def _jobs() -> list[JobRecord]:
    return [
        JobRecord(
            company="Roblox",
            title="QA Engineer",
            board_name="roblox",
            fit_lane="manual_qa",
            status="Applied",
            score=80,
            score_summary="title=26",
        ),
        JobRecord(
            company="Roblox",
            title="QA Analyst",
            board_name="roblox",
            fit_lane="manual_qa",
            status="Interview",
            score=78,
            score_summary="title=26",
        ),
        JobRecord(
            company="Teleo",
            title="QA Automation Engineer",
            board_name="teleo",
            fit_lane="automation_qa",
            status="Applied",
            score=90,
            score_summary="title=20",
        ),
        JobRecord(
            company="Meta",
            title="XR QA",
            board_name="manual_linkedin",
            fit_lane="xr",
            status="Saved",
            score=70,
            score_summary="title=10",
        ),
        JobRecord(
            company="Bad Fit",
            title="Senior QA",
            board_name="verkada",
            fit_lane="weak_match",
            status="Rejected",
            score=20,
            score_summary="title=0",
        ),
        JobRecord(
            company="Fresh Role",
            title="QA Tester",
            board_name="planetlabs",
            fit_lane="manual_qa",
            status="New",
            score=65,
            score_summary="title=26",
        ),
    ]


def test_application_history_export_includes_only_desired_statuses(tmp_path) -> None:
    csv_path = tmp_path / "application_history.csv"

    exported_count = export_application_history_to_csv(_jobs(), csv_path)

    with csv_path.open("r", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert exported_count == 5
    assert len(rows) == 5
    assert all(row["status"] in {"Applied", "Interview", "Rejected", "Saved"} for row in rows)
    assert {row["company"] for row in rows} == {"Roblox", "Teleo", "Meta", "Bad Fit"}


def test_analytics_summaries_count_applied_correctly() -> None:
    jobs = _jobs()

    status_counts = summarize_status_counts(jobs)
    applied_by_company = summarize_applications_by_company(jobs)

    assert status_counts["Applied"] == 2
    assert status_counts["Interview"] == 1
    assert applied_by_company == {"Roblox": 1, "Teleo": 1}


def test_analytics_summaries_group_by_fit_lane_and_board_name() -> None:
    jobs = _jobs()

    applied_by_fit_lane = summarize_applications_by_fit_lane(jobs)
    applied_by_board = summarize_applications_by_board(jobs)

    assert applied_by_fit_lane == {"automation_qa": 1, "manual_qa": 1}
    assert applied_by_board == {"roblox": 1, "teleo": 1}


def test_conversion_metrics_handle_zero_denominators() -> None:
    summary = summarize_conversion_rates([])

    assert summary["exported_candidates"] == 0
    assert summary["applied_per_exported"] == 0.0
    assert summary["interview_per_applied"] == 0.0
    assert summary["saved_per_exported"] == 0.0
