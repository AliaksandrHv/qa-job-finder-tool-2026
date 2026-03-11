from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.exporters import export_jobs_to_csv
from app.models import JobRecord
from app.scoring import assign_resume_variant, detect_fit_lane, score_job


def _config() -> dict:
    return {
        "search": {
            "titles_priority_high": [
                "Manual QA Tester",
                "QA Tester",
                "QA Analyst",
                "QA Engineer",
                "Software QA Engineer",
                "Test Engineer",
            ],
            "titles_priority_medium": [
                "QA Automation Engineer",
                "Junior QA Automation Engineer",
                "Associate QA Engineer",
                "Automation Test Engineer",
                "Software Test Engineer",
                "Quality Engineer",
            ],
            "locations_include": [
                "San Francisco Bay Area",
                "San Francisco, CA",
                "San Jose, CA",
                "Sunnyvale, CA",
                "Mountain View, CA",
                "Santa Clara, CA",
                "Redwood City, CA",
                "Palo Alto, CA",
                "Menlo Park, CA",
                "Fremont, CA",
                "Remote",
            ],
            "locations_exclude": [],
            "keywords_strong": ["playwright", "python", "manual testing", "jira"],
            "keywords_medium": ["validation", "json"],
            "keywords_negative": [
                "8+ years",
                "10+ years",
                "people management",
                "system design",
                "distributed systems",
                "sdet",
                "senior",
            ],
            "company_priority_high": ["Roblox", "Meta"],
            "company_priority_medium": ["Planet", "Apple"],
        },
        "scoring": {
            "title_high_weight": 26,
            "title_medium_weight": 20,
            "keyword_strong_weight": 7,
            "keyword_medium_weight": 3,
            "keyword_negative_weight": -14,
            "bay_area_weight": 12,
            "remote_weight": 8,
            "manual_qa_bonus": 18,
            "automation_qa_bonus": 18,
            "mobile_devices_bonus": 16,
            "xr_bonus": 14,
            "api_bonus": 10,
            "playwright_bonus": 8,
            "typescript_bonus": 6,
            "duplicate_penalty": -100,
            "minimum_score_to_export": 22,
        },
    }


def _days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def test_title_scoring_for_high_priority_role() -> None:
    job = JobRecord(
        title="QA Engineer",
        location="San Francisco, CA",
        description="manual testing regression testing jira",
    )

    scored = score_job(job, _config())

    assert scored.score >= 56
    assert any("title_high_match" in reason for reason in scored.score_reasons)


def test_negative_keyword_scoring_caps_penalty() -> None:
    job = JobRecord(
        title="QA Engineer",
        description="8+ years 10+ years people management system design",
    )

    scored = score_job(job, _config())

    assert scored.score <= -30
    assert scored.should_skip is True
    assert any("negative_signals" in reason for reason in scored.score_reasons)


def test_resume_assignment_prefers_xr_first() -> None:
    job = JobRecord(
        title="QA Engineer",
        description="Playwright TypeScript API testing for VR headset workflows",
    )

    job.fit_lane = detect_fit_lane(job)
    assert assign_resume_variant(job) == "xr_qa"


def test_senior_title_gets_should_skip() -> None:
    job = JobRecord(title="Senior QA Engineer", description="manual testing jira")

    scored = score_job(job, _config())

    assert scored.should_skip is True
    assert any("senior_role" in reason for reason in scored.score_reasons)


def test_director_title_gets_should_skip() -> None:
    job = JobRecord(
        title="Director of QA",
        location="San Francisco, CA",
        description="manual testing jira",
    )

    scored = score_job(job, _config())

    assert scored.should_skip is True
    assert any("senior_role" in reason for reason in scored.score_reasons)


def test_sdet_title_gets_should_skip() -> None:
    job = JobRecord(
        title="Software Development Engineer in Test",
        description="playwright automation test scripts",
    )

    scored = score_job(job, _config())

    assert scored.should_skip is True
    assert any("sdet_role" in reason for reason in scored.score_reasons)


def test_non_qa_software_engineer_is_heavily_penalized() -> None:
    job = JobRecord(
        title="Software Engineer",
        description="python typescript distributed systems",
    )

    scored = score_job(job, _config())

    assert scored.score <= -30
    assert any("non_qa_engineering_role" in reason for reason in scored.score_reasons)
    assert any("no_qa_title_signal" in reason for reason in scored.score_reasons)


def test_missing_review_title_signal_gets_should_skip() -> None:
    job = JobRecord(
        title="IT Operations Specialist",
        location="San Francisco, California",
        description="manual testing mobile android ios",
    )

    scored = score_job(job, _config())

    assert scored.should_skip is True
    assert "missing_review_title_signal" in scored.score_reasons


def test_manual_qa_title_scores_above_generic_software_engineer() -> None:
    manual_job = JobRecord(
        title="QA Analyst",
        description="manual testing regression testing jira bug reporting",
    )
    generic_job = JobRecord(
        title="Software Engineer",
        description="manual testing regression testing jira bug reporting",
    )

    scored_manual = score_job(manual_job, _config())
    scored_generic = score_job(generic_job, _config())

    assert scored_manual.score > scored_generic.score


def test_manual_qa_plain_title_bonus_applies() -> None:
    job = JobRecord(
        title="QA Analyst",
        description="manual testing regression testing jira bug reporting",
    )

    scored = score_job(job, _config())

    assert any("manual_qa_plain_title_bonus" in reason for reason in scored.score_reasons)


def test_automation_qa_title_scores_correctly() -> None:
    job = JobRecord(
        title="QA Automation Engineer",
        description="playwright automation python test scripts api automation",
    )

    scored = score_job(job, _config())

    assert scored.score >= 50
    assert scored.fit_lane == "automation_qa"
    assert any("automation_title_bonus" in reason for reason in scored.score_reasons)


def test_manual_qa_cluster_adds_score() -> None:
    job = JobRecord(
        title="QA Analyst",
        description="manual testing regression testing functional testing jira",
    )

    scored = score_job(job, _config())

    assert any("cluster_manual_qa_core" in reason for reason in scored.score_reasons)


def test_automation_qa_cluster_adds_score() -> None:
    job = JobRecord(
        title="QA Automation Engineer",
        description="automation playwright selenium python test scripts",
    )

    scored = score_job(job, _config())

    assert any("cluster_automation_qa_core" in reason for reason in scored.score_reasons)


def test_mobile_device_cluster_adds_score() -> None:
    job = JobRecord(
        title="QA Engineer",
        description="mobile android ios devices hardware adb",
    )

    scored = score_job(job, _config())

    assert any("cluster_mobile_device_qa" in reason for reason in scored.score_reasons)


def test_xr_cluster_adds_score() -> None:
    job = JobRecord(
        title="QA Engineer",
        description="vr xr mixed reality headset",
    )

    scored = score_job(job, _config())

    assert any("cluster_xr_qa" in reason for reason in scored.score_reasons)


def test_api_cluster_adds_score() -> None:
    job = JobRecord(
        title="QA Automation Engineer",
        description="api testing postman rest json response validation",
    )

    scored = score_job(job, _config())

    assert any("cluster_api_qa" in reason for reason in scored.score_reasons)


def test_fit_lane_detection_for_manual_qa() -> None:
    job = JobRecord(
        title="QA Analyst",
        description="manual testing regression testing exploratory testing test cases jira",
    )

    assert detect_fit_lane(job) == "manual_qa"


def test_fit_lane_detection_for_automation_qa() -> None:
    job = JobRecord(
        title="QA Automation Engineer",
        description="playwright selenium automation python typescript test scripts",
    )

    assert detect_fit_lane(job) == "automation_qa"


def test_fit_lane_detection_for_mobile_devices() -> None:
    job = JobRecord(
        title="QA Engineer",
        description="mobile android ios devices hardware adb logcat",
    )

    assert detect_fit_lane(job) == "mobile_devices"


def test_fit_lane_detection_for_xr() -> None:
    job = JobRecord(
        title="QA Engineer",
        description="vr xr mixed reality headset usability testing",
    )

    assert detect_fit_lane(job) == "xr"


def test_recent_posting_boost_for_zero_to_three_days() -> None:
    job = JobRecord(
        title="QA Engineer",
        posted_at=_days_ago(2),
        description="manual testing regression testing",
    )

    scored = score_job(job, _config())

    assert any("recent_posting_0_3_days" in reason for reason in scored.score_reasons)


def test_recent_posting_boost_for_four_to_seven_days() -> None:
    job = JobRecord(
        title="QA Engineer",
        posted_at=_days_ago(6),
        description="manual testing regression testing",
    )

    scored = score_job(job, _config())

    assert any("recent_posting_4_7_days" in reason for reason in scored.score_reasons)


def test_non_california_location_gets_should_skip() -> None:
    job = JobRecord(
        title="QA Engineer",
        location="Paris",
        description="manual testing regression testing",
    )

    scored = score_job(job, _config())

    assert scored.should_skip is True
    assert "outside_target_location" in scored.score_reasons


def test_california_location_is_accepted() -> None:
    job = JobRecord(
        title="QA Engineer",
        location="San Mateo, CA, United States",
        description="manual testing regression testing",
    )

    scored = score_job(job, _config())

    assert scored.should_skip is False
    assert any("location_fit" in reason for reason in scored.score_reasons)


def test_unknown_posted_at_does_not_crash() -> None:
    job = JobRecord(
        title="QA Engineer",
        posted_at="not-a-date",
        description="manual testing regression testing",
    )

    scored = score_job(job, _config())

    assert isinstance(scored.score, int)
    assert not any("recent_posting_" in reason for reason in scored.score_reasons)


def test_high_priority_company_boost() -> None:
    job = JobRecord(
        company="Roblox",
        title="QA Engineer",
        description="manual testing regression testing",
    )

    scored = score_job(job, _config())

    assert any("high_priority_company" in reason for reason in scored.score_reasons)


def test_medium_priority_company_boost() -> None:
    job = JobRecord(
        company="Planet Labs",
        title="QA Engineer",
        description="manual testing regression testing",
    )

    scored = score_job(job, _config())

    assert any("medium_priority_company" in reason for reason in scored.score_reasons)


def test_title_fit_mismatch_penalty() -> None:
    job = JobRecord(
        title="Software Engineer",
        description="mobile android ios devices hardware",
    )

    scored = score_job(job, _config())

    assert scored.fit_lane == "mobile_devices"
    assert any("title_fit_mismatch" in reason for reason in scored.score_reasons)


def test_engineering_without_qa_cluster_penalty() -> None:
    job = JobRecord(
        title="Engineer",
        description="playwright selenium python automation",
    )

    scored = score_job(job, _config())

    assert any("cluster_engineering_without_qa" in reason for reason in scored.score_reasons)


def test_product_engineering_cluster_penalty() -> None:
    job = JobRecord(
        title="Backend Engineer",
        description="api rest json python",
    )

    scored = score_job(job, _config())

    assert any("cluster_product_engineering_role" in reason for reason in scored.score_reasons)


def test_mixed_fit_lane_when_manual_and_automation_clusters_fire() -> None:
    job = JobRecord(
        title="QA Engineer",
        description=(
            "manual testing regression testing bug reporting jira "
            "automation playwright python test scripts"
        ),
    )

    scored = score_job(job, _config())

    assert scored.fit_lane == "mixed"
    assert any("cluster_manual_qa_core" in reason for reason in scored.score_reasons)
    assert any("cluster_automation_qa_core" in reason for reason in scored.score_reasons)


def test_score_summary_is_populated() -> None:
    job = JobRecord(
        title="QA Engineer",
        posted_at=_days_ago(2),
        company="Roblox",
        description="manual testing regression testing jira",
    )

    scored = score_job(job, _config())

    assert scored.score_summary
    assert "title=" in scored.score_summary
    assert "clusters=" in scored.score_summary
    assert "company=" in scored.score_summary


def test_export_excludes_should_skip_jobs(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    jobs = [
        JobRecord(
            company="Good QA",
            title="QA Engineer",
            source="greenhouse",
            fit_lane="manual_qa",
            resume_variant="manual_qa",
            score=50,
            score_summary="title=26; keywords=7; bonuses=18; clusters=18; recency=0; company=0; penalties=0",
            score_reasons=["title_high_match (+26)"],
            tailored_bullets=["Manual bullet"],
            intro_paragraph="Intro",
        ),
        JobRecord(
            company="Bad Fit",
            title="Senior Software Engineer",
            source="lever",
            fit_lane="weak_match",
            resume_variant="manual_qa",
            score=90,
            should_skip=True,
            score_summary="title=0; keywords=14; bonuses=0; clusters=0; recency=0; company=0; penalties=-60",
            score_reasons=["senior_role (-35)"],
            tailored_bullets=["Skip bullet"],
            intro_paragraph="Skip intro",
        ),
    ]

    exported_count = export_jobs_to_csv(jobs, csv_path, max_rows=10, minimum_score=22)
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()

    assert exported_count == 1
    assert len(lines) == 2
    assert "Bad Fit" not in lines[1]


def test_export_excludes_applied_by_default(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    jobs = [
        JobRecord(company="Example", title="QA Engineer", status="Applied", score=60),
        JobRecord(company="Example", title="QA Analyst", status="New", score=55),
    ]

    exported_count = export_jobs_to_csv(jobs, csv_path, max_rows=10, minimum_score=22)
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()

    assert exported_count == 1
    assert len(lines) == 2
    assert "Applied" not in lines[1]


def test_export_includes_saved_by_default(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    jobs = [
        JobRecord(company="Example", title="QA Engineer", status="Saved", score=60),
    ]

    exported_count = export_jobs_to_csv(jobs, csv_path, max_rows=10, minimum_score=22)
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()

    assert exported_count == 1
    assert len(lines) == 2
    assert "Saved" in lines[1]


def test_export_only_unseen_mode_exports_only_new(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    jobs = [
        JobRecord(company="Example", title="QA Engineer", status="Saved", score=60),
        JobRecord(company="Example", title="QA Analyst", status="New", score=55),
    ]

    exported_count = export_jobs_to_csv(
        jobs,
        csv_path,
        max_rows=10,
        minimum_score=22,
        export_only_unseen=True,
    )
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()

    assert exported_count == 1
    assert len(lines) == 2
    assert "QA Analyst" in lines[1]


def test_lane_cap_limits_export_counts(tmp_path: Path) -> None:
    csv_path = tmp_path / "jobs.csv"
    jobs = [
        JobRecord(company="A", title="QA Analyst", fit_lane="manual_qa", score=90),
        JobRecord(company="B", title="QA Tester", fit_lane="manual_qa", score=80),
        JobRecord(company="C", title="XR QA", fit_lane="xr", score=95),
        JobRecord(company="D", title="VR QA", fit_lane="xr", score=85),
    ]

    exported_count = export_jobs_to_csv(
        jobs,
        csv_path,
        max_rows=10,
        minimum_score=22,
        max_per_fit_lane={"manual_qa": 1, "xr": 1},
    )
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()

    assert exported_count == 2
    assert len(lines) == 3
    assert "B" not in "\n".join(lines)
    assert "D" not in "\n".join(lines)
