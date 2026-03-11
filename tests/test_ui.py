from pathlib import Path

from app.models import JobRecord
from app.ui import (
    _configured_resume_path,
    _job_matches_topic_mention,
    _matches_topic_mentions,
    _normalized_resume_extension,
    _recommended_resume_variant,
    _resume_file_mime_type,
    _resume_candidate_paths,
    _save_uploaded_resume,
    _resume_status_label,
    _resume_variant_default_index,
    _resume_variant_keys,
    _resume_variant_label,
    _resume_variant_path,
    _reviewable_jobs,
    _role_type_label,
    _role_type_labels,
    _topic_mention_labels,
)


def _config() -> dict:
    return {
        "search": {
            "locations_include": [
                "California",
                "San Francisco, CA",
                "San Jose, CA",
            ]
        },
        "resumes": {
            "manual_qa": {"label": "Manual QA Resume", "path": "data/resumes/manual.pdf"},
            "automation_qa": {
                "label": "Automation QA Resume",
                "path": "data/resumes/automation.pdf",
            },
            "mobile_devices_qa": {
                "label": "Mobile / Devices QA Resume",
                "path": "data/resumes/mobile.pdf",
            },
            "xr_qa": {"label": "XR / AR / VR QA Resume", "path": "data/resumes/xr.pdf"},
        },
    }


def test_reviewable_jobs_hides_skipped_and_out_of_scope_rows() -> None:
    jobs = [
        JobRecord(
            title="Senior QA Engineer",
            location="San Francisco, CA",
            should_skip=True,
        ),
        JobRecord(
            title="QA Engineer",
            location="Paris",
        ),
        JobRecord(
            title="IT Operations Specialist",
            location="San Francisco, California",
        ),
        JobRecord(
            title="QA Engineer",
            location="San Jose, CA",
        ),
    ]

    reviewable_jobs = _reviewable_jobs(jobs, _config())

    assert len(reviewable_jobs) == 1
    assert reviewable_jobs[0].title == "QA Engineer"
    assert reviewable_jobs[0].location == "San Jose, CA"


def test_role_type_labels_are_human_readable_and_include_zero_count_tracks() -> None:
    jobs = [
        JobRecord(title="QA Engineer", fit_lane="manual_qa"),
        JobRecord(title="QA Engineer", fit_lane="manual_qa"),
        JobRecord(title="QA Engineer", fit_lane="xr"),
    ]

    labels = _role_type_labels(jobs)

    assert labels["manual_qa"] == "Manual QA (2)"
    assert labels["automation_qa"] == "QA Automation (0)"
    assert labels["xr"] == "XR / AR / VR QA (1)"


def test_role_type_label_formats_internal_keys() -> None:
    assert _role_type_label("automation_qa") == "QA Automation"
    assert _role_type_label("mobile_devices") == "Mobile / Devices QA"


def test_topic_mention_labels_include_counts() -> None:
    jobs = [
        JobRecord(title="XR QA Engineer", description="Virtual reality headset"),
        JobRecord(title="Autonomy Test Engineer", description="self-driving systems"),
        JobRecord(title="IT Support Specialist", description="Russian language required"),
        JobRecord(title="AI Language Specialist", description="Russian language and LLM evaluation"),
    ]

    labels = _topic_mention_labels(jobs)

    assert labels["xr_ar_vr"] == "AR / VR / XR (1)"
    assert labels["autonomous_vehicles"] == "Autonomous vehicles (1)"
    assert labels["it_russian"] == "IT + Russian language (1)"
    assert labels["ai_russian"] == "AI + Russian language (1)"


def test_job_matches_topic_mentions_for_requested_topics() -> None:
    xr_job = JobRecord(title="XR QA Engineer", description="Virtual reality headset testing")
    autonomous_job = JobRecord(title="Autonomy Test Engineer", description="Driverless vehicle safety")
    it_russian_job = JobRecord(
        title="IT Support Specialist",
        description="Russian language required for technical support",
    )
    ai_russian_job = JobRecord(
        title="AI Language Specialist",
        description="Russian language data for large language model evaluation",
    )
    russian_only_job = JobRecord(
        title="Operations Specialist",
        description="Russian language required",
    )

    assert _job_matches_topic_mention(xr_job, "xr_ar_vr") is True
    assert _job_matches_topic_mention(autonomous_job, "autonomous_vehicles") is True
    assert _job_matches_topic_mention(it_russian_job, "it_russian") is True
    assert _job_matches_topic_mention(ai_russian_job, "ai_russian") is True
    assert _job_matches_topic_mention(russian_only_job, "it_russian") is False
    assert _job_matches_topic_mention(russian_only_job, "ai_russian") is False


def test_matches_topic_mentions_uses_or_semantics() -> None:
    xr_job = JobRecord(title="XR QA Engineer", description="Mixed reality headset")
    plain_job = JobRecord(title="QA Engineer", description="Manual testing")

    assert _matches_topic_mentions(xr_job, ["xr_ar_vr", "ai_russian"]) is True
    assert _matches_topic_mentions(plain_job, ["xr_ar_vr", "ai_russian"]) is False
    assert _matches_topic_mentions(plain_job, []) is True


def test_resume_variant_label_uses_configured_labels() -> None:
    assert _resume_variant_label("automation_qa", _config()) == "Automation QA Resume"
    assert _resume_variant_label("mobile_devices_qa", _config()) == (
        "Mobile / Devices QA Resume"
    )


def test_resume_variant_label_falls_back_to_title_case() -> None:
    assert _resume_variant_label("custom_variant", _config()) == "Custom Variant"


def test_resume_variant_keys_follow_config_order() -> None:
    assert _resume_variant_keys(_config()) == [
        "manual_qa",
        "automation_qa",
        "mobile_devices_qa",
        "xr_qa",
    ]


def test_recommended_resume_variant_defaults_to_manual() -> None:
    assert _recommended_resume_variant(JobRecord()) == "manual_qa"
    assert _recommended_resume_variant(JobRecord(resume_variant="xr_qa")) == "xr_qa"


def test_resume_variant_default_index_uses_recommended_variant() -> None:
    assert _resume_variant_default_index("automation_qa", _config()) == 1
    assert _resume_variant_default_index("unknown_variant", _config()) == 0


def test_resume_variant_path_uses_absolute_and_relative_paths(tmp_path: Path) -> None:
    absolute_resume = tmp_path / "resume.pdf"
    absolute_resume.write_bytes(b"pdf")
    config = _config()
    config["resumes"]["manual_qa"]["path"] = str(absolute_resume)

    resolved_path = _resume_variant_path("manual_qa", config)

    assert resolved_path == absolute_resume
    assert _resume_variant_path("missing_variant", config) is None


def test_resume_variant_path_finds_alternative_allowed_extension(tmp_path: Path) -> None:
    configured_resume = tmp_path / "manual_resume.pdf"
    alternative_resume = tmp_path / "manual_resume.docx"
    alternative_resume.write_bytes(b"docx")
    config = _config()
    config["resumes"]["manual_qa"]["path"] = str(configured_resume)

    assert _resume_variant_path("manual_qa", config) == alternative_resume


def test_configured_resume_path_returns_exact_config_path(tmp_path: Path) -> None:
    configured_resume = tmp_path / "manual_resume.pdf"
    config = _config()
    config["resumes"]["manual_qa"]["path"] = str(configured_resume)

    assert _configured_resume_path("manual_qa", config) == configured_resume


def test_resume_candidate_paths_include_allowed_extensions(tmp_path: Path) -> None:
    configured_resume = tmp_path / "manual_resume.pdf"
    config = _config()
    config["resumes"]["manual_qa"]["path"] = str(configured_resume)

    candidate_paths = _resume_candidate_paths("manual_qa", config)

    assert configured_resume in candidate_paths
    assert tmp_path / "manual_resume.doc" in candidate_paths
    assert tmp_path / "manual_resume.docx" in candidate_paths


def test_save_uploaded_resume_uses_uploaded_extension_and_replaces_old_file(tmp_path: Path) -> None:
    old_resume = tmp_path / "manual_resume.pdf"
    old_resume.write_bytes(b"old")
    config = _config()
    config["resumes"]["manual_qa"]["path"] = str(old_resume)

    saved_path = _save_uploaded_resume("manual_qa", "resume.docx", b"new", config)

    assert saved_path == tmp_path / "manual_resume.docx"
    assert saved_path.read_bytes() == b"new"
    assert not old_resume.exists()


def test_normalized_resume_extension_accepts_supported_types() -> None:
    assert _normalized_resume_extension("resume.PDF") == ".pdf"
    assert _normalized_resume_extension("resume.docx") == ".docx"
    assert _normalized_resume_extension("resume.txt") is None


def test_resume_file_mime_type_matches_extension() -> None:
    assert _resume_file_mime_type(Path("resume.pdf")) == "application/pdf"
    assert (
        _resume_file_mime_type(Path("resume.docx"))
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


def test_resume_status_label_reports_missing_file_and_available(tmp_path: Path) -> None:
    config = _config()
    assert _resume_status_label("manual_qa", config) == "missing file"

    available_resume = tmp_path / "manual.pdf"
    available_resume.write_bytes(b"pdf")
    config["resumes"]["manual_qa"]["path"] = str(available_resume)

    assert _resume_status_label("manual_qa", config) == "available"


def test_resume_status_label_reports_not_configured() -> None:
    config = _config()
    config["resumes"]["manual_qa"]["path"] = ""

    assert _resume_status_label("manual_qa", config) == "not configured"
