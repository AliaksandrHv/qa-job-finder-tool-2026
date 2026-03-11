from __future__ import annotations

from dataclasses import replace
from math import ceil
from pathlib import Path

import streamlit as st

from app.analytics import (
    summarize_applications_by_board,
    summarize_applications_by_fit_lane,
    summarize_conversion_rates,
    summarize_status_counts,
)
from app.config import load_config, resolve_project_path
from app.models import JobRecord
from app.scoring import XR_TERMS, contains_term, has_review_title_signal, is_target_location
from app.storage import load_all_jobs, save_jobs

STATUS_OPTIONS = ["New", "Saved", "Applied", "Rejected", "Interview"]
DEFAULT_PAGE_SIZE = 25
PAGE_SIZE_OPTIONS = [10, 25, 50, 100]
APP_TITLE = "QA Job Finder Tool 2026"
ROLE_TYPE_LABELS = {
    "manual_qa": "Manual QA",
    "automation_qa": "QA Automation",
    "mobile_devices": "Mobile / Devices QA",
    "xr": "XR / AR / VR QA",
    "mixed": "Hybrid QA",
    "weak_match": "Weak match",
    "unknown": "Unknown",
}
ROLE_TYPE_ORDER = [
    "manual_qa",
    "automation_qa",
    "mobile_devices",
    "xr",
    "mixed",
    "weak_match",
]
RESUME_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_RESUME_EXTENSIONS = tuple(RESUME_MIME_TYPES)
XR_FILTER_TERMS = XR_TERMS + [
    "augmented reality",
    "virtual reality",
    "spatial computing",
]
AUTONOMOUS_VEHICLE_TERMS = [
    "autonomous",
    "autonomy",
    "autonomous vehicle",
    "autonomous vehicles",
    "self driving",
    "self-driving",
    "driverless",
    "robotaxi",
    "adas",
]
RUSSIAN_LANGUAGE_TERMS = [
    "russian",
    "russian language",
    "russian speaker",
    "russian speaking",
    "fluent russian",
    "native russian",
    "cyrillic",
]
IT_RUSSIAN_TERMS = [
    "it support",
    "it admin",
    "it operations",
    "technical support",
    "help desk",
    "helpdesk",
    "service desk",
    "systems administrator",
    "system administrator",
    "network administrator",
    "desktop support",
    "support engineer",
    "support specialist",
    "information technology",
]
AI_RUSSIAN_TERMS = [
    "ai",
    "artificial intelligence",
    "machine learning",
    "llm",
    "large language model",
    "language model",
    "nlp",
    "generative ai",
    "genai",
    "prompt engineering",
    "ai trainer",
    "ai tutor",
    "ai annotator",
]
TOPIC_MENTION_LABELS = {
    "xr_ar_vr": "AR / VR / XR",
    "autonomous_vehicles": "Autonomous vehicles",
    "it_russian": "IT + Russian language",
    "ai_russian": "AI + Russian language",
}
TOPIC_MENTION_ORDER = [
    "xr_ar_vr",
    "autonomous_vehicles",
    "it_russian",
    "ai_russian",
]


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, layout="wide")
    st.title(APP_TITLE)
    st.caption("Local SQLite review UI for scored QA job leads.")

    config = load_config()
    sqlite_path = resolve_project_path(config["output"]["sqlite_path"])
    minimum_export_score = int(config["scoring"]["minimum_score_to_export"])

    all_jobs = load_all_jobs(sqlite_path)
    if not all_jobs:
        st.info("No jobs found in SQLite yet. Run the pipeline first with `python -m app.main`.")
        return

    reviewable_jobs = _reviewable_jobs(all_jobs, config)

    st.sidebar.header("Filters")
    show_hidden_jobs = st.sidebar.checkbox(
        "Show skipped / out-of-scope jobs",
        value=False,
        help=(
            "Hidden by default: senior/director roles, non-California locations, "
            "and titles without QA/test/quality signals."
        ),
    )
    st.sidebar.caption("Leave Status empty to view all statuses.")
    _render_resume_upload_panel(config)
    _render_resume_status_panel(config)

    jobs = all_jobs if show_hidden_jobs else reviewable_jobs
    filtered_jobs = _render_filters(jobs, minimum_export_score)
    paged_jobs = _render_pagination(filtered_jobs)

    st.caption(
        f"{len(reviewable_jobs)} reviewable jobs found out of {len(all_jobs)} stored jobs."
    )
    st.subheader(
        f"Jobs ({len(filtered_jobs)} shown / {len(jobs)} in current scope / {len(all_jobs)} stored)"
    )
    st.dataframe(
        [_job_table_row(job, config) for job in paged_jobs],
        use_container_width=True,
        hide_index=True,
        column_config={
            "job_url": st.column_config.LinkColumn("job_url"),
        },
    )

    analytics_column, review_column = st.columns((1, 2))
    with analytics_column:
        _render_analytics_panel(reviewable_jobs, minimum_export_score)
    with review_column:
        _render_job_review(paged_jobs, sqlite_path, config)


def _render_filters(
    jobs: list[JobRecord],
    minimum_export_score: int,
) -> list[JobRecord]:
    if not jobs:
        return []

    status_options = sorted({(job.status or "New").strip() or "New" for job in jobs})
    role_type_labels = _role_type_labels(jobs)
    fit_lane_options = list(role_type_labels)
    topic_mention_labels = _topic_mention_labels(jobs)
    topic_mention_options = list(topic_mention_labels)
    company_options = sorted({job.company.strip() for job in jobs if job.company.strip()})

    search_query = st.sidebar.text_input("Search", value="").strip().lower()
    selected_statuses = st.sidebar.multiselect("Status", options=status_options, default=[])
    selected_fit_lanes = st.sidebar.multiselect(
        "Role type",
        options=fit_lane_options,
        default=[],
        format_func=role_type_labels.get,
        help="Choose the QA role category you want to review.",
    )
    selected_topic_mentions = st.sidebar.multiselect(
        "Topic mentions",
        options=topic_mention_options,
        default=[],
        format_func=topic_mention_labels.get,
        help=(
            "Matches mentions in title, description, location, or notes. "
            "Selecting multiple topics shows jobs that match any selected topic."
        ),
    )
    selected_companies = st.sidebar.multiselect("Company", options=company_options, default=[])
    score_values = [job.score for job in jobs]
    default_minimum_score = min(
        max(minimum_export_score, min(score_values)),
        max(score_values),
    )
    minimum_score = st.sidebar.slider(
        "Minimum match score",
        min_value=min(score_values),
        max_value=max(score_values),
        value=default_minimum_score,
        help=(
            "Higher scores are better matches based on title, QA/test keywords, "
            "location fit, and penalties for weak or out-of-scope roles."
        ),
    )
    st.sidebar.caption(
        "Match score guide: under 22 = weak, 22+ = exportable, 40+ = solid, "
        "70+ = strong, 100+ = excellent."
    )

    filtered_jobs = [
        job
        for job in jobs
        if job.score >= minimum_score
        and _matches_filter((job.status or "New").strip() or "New", selected_statuses)
        and _matches_filter((job.fit_lane or "").strip() or "unknown", selected_fit_lanes)
        and _matches_topic_mentions(job, selected_topic_mentions)
        and _matches_filter(job.company.strip(), selected_companies)
        and _matches_search(job, search_query)
    ]
    return sorted(
        filtered_jobs,
        key=lambda job: (-job.score, job.company.lower(), job.title.lower()),
    )


def _render_pagination(jobs: list[JobRecord]) -> list[JobRecord]:
    if not jobs:
        return []

    page_size = st.sidebar.selectbox(
        "Rows per page",
        options=PAGE_SIZE_OPTIONS,
        index=PAGE_SIZE_OPTIONS.index(DEFAULT_PAGE_SIZE),
    )
    total_pages = max(ceil(len(jobs) / page_size), 1)
    current_page = st.sidebar.selectbox(
        "Page",
        options=list(range(1, total_pages + 1)),
        index=0,
        help="Choose which page of matching jobs to review.",
    )
    st.sidebar.caption(f"{total_pages} page(s) available.")

    start_index = (current_page - 1) * page_size
    end_index = start_index + page_size
    st.caption(
        f"Showing page {current_page} of {total_pages} "
        f"({start_index + 1}-{min(end_index, len(jobs))} of {len(jobs)})"
    )
    return jobs[start_index:end_index]


def _render_resume_upload_panel(config: dict) -> None:
    st.sidebar.markdown("**Upload resumes**")
    with st.sidebar.form("resume-upload-form", clear_on_submit=True):
        selected_resume_variant = st.selectbox(
            "Resume variant",
            options=_resume_variant_keys(config),
            format_func=lambda value: _resume_variant_label(value, config),
            help="Choose which local resume slot to replace.",
        )
        uploaded_file = st.file_uploader(
            "Choose resume file",
            type=[extension.lstrip(".") for extension in ALLOWED_RESUME_EXTENSIONS],
            accept_multiple_files=False,
        )
        submitted = st.form_submit_button("Save resume", use_container_width=True)

    if not submitted:
        return

    if uploaded_file is None:
        st.sidebar.warning("Choose a resume file before saving.")
        return

    try:
        saved_path = _save_uploaded_resume(
            selected_resume_variant,
            uploaded_file.name,
            uploaded_file.getvalue(),
            config,
        )
    except ValueError as exc:
        st.sidebar.error(str(exc))
        return

    st.sidebar.success(
        f"Saved {_resume_variant_label(selected_resume_variant, config)} to {saved_path.name}."
    )


def _render_resume_status_panel(config: dict) -> None:
    st.sidebar.markdown("**Resume files**")
    for resume_variant in _resume_variant_keys(config):
        label = _resume_variant_label(resume_variant, config)
        status_label = _resume_status_label(resume_variant, config)
        st.sidebar.caption(f"{label}: {status_label}")


def _render_analytics_panel(
    jobs: list[JobRecord],
    minimum_export_score: int,
) -> None:
    st.subheader("Analytics")
    status_counts = summarize_status_counts(jobs)
    applied_by_fit_lane = summarize_applications_by_fit_lane(jobs)
    applied_by_board = summarize_applications_by_board(jobs)
    export_candidate_jobs = [
        job for job in jobs if not job.should_skip and job.score >= minimum_export_score
    ]
    conversion_rates = summarize_conversion_rates(export_candidate_jobs)

    st.markdown("**Status counts**")
    st.json(status_counts)

    st.markdown("**Applied by fit lane**")
    st.json(applied_by_fit_lane)

    st.markdown("**Applied by board**")
    st.json(applied_by_board)

    st.markdown("**Conversion metrics**")
    st.write(f"Applied / exported: {conversion_rates['applied_per_exported']:.2f}")
    st.write(f"Interview / applied: {conversion_rates['interview_per_applied']:.2f}")
    st.write(f"Saved / exported: {conversion_rates['saved_per_exported']:.2f}")


def _render_job_review(
    jobs: list[JobRecord],
    sqlite_path: Path,
    config: dict,
) -> None:
    st.subheader("Review")
    if not jobs:
        st.info("No jobs match the current filters.")
        return

    for index, job in enumerate(jobs, start=1):
        header = f"{index}. {job.company or 'Unknown Company'} - {job.title or 'Untitled'}"
        with st.expander(header):
            recommended_resume_variant = _recommended_resume_variant(job)
            selected_resume_variant = st.selectbox(
                "Resume to use",
                options=_resume_variant_keys(config),
                index=_resume_variant_default_index(recommended_resume_variant, config),
                format_func=lambda value: _resume_variant_label(value, config),
                key=_job_widget_key("resume-variant", job, index),
                help="Choose which local resume file to use when you apply manually.",
            )

            st.write(f"**Score:** {job.score}")
            st.write(f"**Location:** {job.location or 'Unknown'}")
            st.write(f"**Role type:** {_role_type_label(job.fit_lane)}")
            st.write(
                f"**Recommended resume:** {_resume_variant_label(recommended_resume_variant, config)}"
            )
            st.write(f"**Board:** {job.board_name or 'unknown'}")
            st.write(f"**Status:** {job.status or 'New'}")
            if job.status_updated_at:
                st.write(f"**Status updated:** {job.status_updated_at}")
            if job.score_summary:
                st.write(f"**Score summary:** {job.score_summary}")
            _render_resume_actions(
                selected_resume_variant,
                job,
                index,
                config,
            )

            note_key = _job_widget_key("note", job, index)
            edited_notes = st.text_area(
                "Notes",
                value=job.notes,
                key=note_key,
                height=100,
            )
            if st.button("Save notes", key=_job_widget_key("save-notes", job, index)):
                _save_job(job, sqlite_path, notes=edited_notes)
                st.success(f"Saved notes for {job.company} - {job.title}")
                st.rerun()

            action_columns = st.columns(len(STATUS_OPTIONS))
            for button_column, status in zip(action_columns, STATUS_OPTIONS):
                button_key = _job_widget_key(f"status-{status}", job, index)
                if button_column.button(status, key=button_key, use_container_width=True):
                    _save_job(job, sqlite_path, status=status, notes=edited_notes)
                    st.success(f"Updated status to {status} for {job.company} - {job.title}")
                    st.rerun()


def _save_job(
    job: JobRecord,
    sqlite_path: Path,
    status: str | None = None,
    notes: str | None = None,
) -> None:
    updated_job = replace(
        job,
        status=status if status is not None else job.status,
        notes=notes if notes is not None else job.notes,
    )
    save_jobs([updated_job], sqlite_path)


def _job_table_row(job: JobRecord, config: dict) -> dict[str, str | int]:
    return {
        "score": job.score,
        "company": job.company,
        "title": job.title,
        "location": job.location,
        "role_type": _role_type_label(job.fit_lane),
        "resume": _resume_variant_label(job.resume_variant, config),
        "board_name": job.board_name,
        "status": job.status,
        "job_url": job.job_url,
    }


def _reviewable_jobs(
    jobs: list[JobRecord],
    config: dict,
) -> list[JobRecord]:
    return [job for job in jobs if _is_reviewable_job(job, config)]


def _is_reviewable_job(job: JobRecord, config: dict) -> bool:
    if job.should_skip:
        return False
    if not has_review_title_signal(job.title):
        return False
    return is_target_location(job.location, config["search"])


def _role_type_label(fit_lane: str | None) -> str:
    lane_key = (fit_lane or "unknown").strip().lower() or "unknown"
    return ROLE_TYPE_LABELS.get(lane_key, lane_key.replace("_", " ").title())


def _role_type_labels(jobs: list[JobRecord]) -> dict[str, str]:
    counts: dict[str, int] = {}
    for job in jobs:
        lane_key = (job.fit_lane or "unknown").strip().lower() or "unknown"
        counts[lane_key] = counts.get(lane_key, 0) + 1

    ordered_keys = [key for key in ROLE_TYPE_ORDER if key in ROLE_TYPE_LABELS]
    extra_keys = sorted(key for key in counts if key not in ordered_keys)
    all_keys = [*ordered_keys, *extra_keys]

    return {
        key: f"{_role_type_label(key)} ({counts.get(key, 0)})"
        for key in all_keys
    }


def _topic_mention_labels(jobs: list[JobRecord]) -> dict[str, str]:
    counts = {
        topic_key: sum(1 for job in jobs if _job_matches_topic_mention(job, topic_key))
        for topic_key in TOPIC_MENTION_ORDER
    }
    return {
        topic_key: f"{TOPIC_MENTION_LABELS[topic_key]} ({counts.get(topic_key, 0)})"
        for topic_key in TOPIC_MENTION_ORDER
    }


def _resume_variant_label(resume_variant: str | None, config: dict) -> str:
    variant_key = (resume_variant or "manual_qa").strip() or "manual_qa"
    resumes = config.get("resumes", {})
    if variant_key in resumes:
        label = str(resumes[variant_key].get("label", "")).strip()
        if label:
            return label
    return variant_key.replace("_", " ").title()


def _resume_variant_keys(config: dict) -> list[str]:
    resumes = config.get("resumes", {})
    if isinstance(resumes, dict) and resumes:
        return list(resumes)
    return ["manual_qa"]


def _recommended_resume_variant(job: JobRecord) -> str:
    return (job.resume_variant or "manual_qa").strip() or "manual_qa"


def _resume_variant_default_index(recommended_variant: str, config: dict) -> int:
    options = _resume_variant_keys(config)
    if recommended_variant in options:
        return options.index(recommended_variant)
    return 0


def _render_resume_actions(
    resume_variant: str,
    job: JobRecord,
    index: int,
    config: dict,
) -> None:
    resume_path = _resume_variant_path(resume_variant, config)
    button_columns = st.columns(2)

    if job.job_url:
        button_columns[0].link_button("Open job", job.job_url, use_container_width=True)

    if resume_path is None:
        button_columns[1].button(
            "Resume not configured",
            disabled=True,
            key=_job_widget_key("resume-missing-config", job, index),
            use_container_width=True,
        )
        st.caption(
            "Set a local resume path for this variant in `config/config.json` to enable downloads."
        )
        return

    if not resume_path.exists():
        button_columns[1].button(
            "Resume file missing",
            disabled=True,
            key=_job_widget_key("resume-missing-file", job, index),
            use_container_width=True,
        )
        st.caption(f"Expected local file: {resume_path}")
        return

    button_columns[1].download_button(
        "Download resume",
        data=_load_resume_file(str(resume_path)),
        file_name=resume_path.name,
        mime=_resume_file_mime_type(resume_path),
        key=_job_widget_key("resume-download", job, index),
        use_container_width=True,
    )
    st.caption(f"Local resume file: {resume_path}")


def _resume_variant_path(resume_variant: str | None, config: dict) -> Path | None:
    candidate_paths = _resume_candidate_paths(resume_variant, config)
    for candidate_path in candidate_paths:
        if candidate_path.exists():
            return candidate_path

    return _configured_resume_path(resume_variant, config)


def _configured_resume_path(resume_variant: str | None, config: dict) -> Path | None:
    variant_key = (resume_variant or "manual_qa").strip() or "manual_qa"
    resumes = config.get("resumes", {})
    if variant_key not in resumes:
        return None

    raw_path = str(resumes[variant_key].get("path", "")).strip()
    if not raw_path:
        return None
    return resolve_project_path(raw_path)


def _resume_candidate_paths(resume_variant: str | None, config: dict) -> list[Path]:
    configured_path = _configured_resume_path(resume_variant, config)
    if configured_path is None:
        return []

    candidate_paths = [configured_path]
    for extension in ALLOWED_RESUME_EXTENSIONS:
        candidate_path = configured_path.with_suffix(extension)
        if candidate_path not in candidate_paths:
            candidate_paths.append(candidate_path)
    return candidate_paths


def _save_uploaded_resume(
    resume_variant: str,
    uploaded_filename: str,
    content: bytes,
    config: dict,
) -> Path:
    resume_extension = _normalized_resume_extension(uploaded_filename)
    if resume_extension is None:
        allowed_values = ", ".join(ALLOWED_RESUME_EXTENSIONS)
        raise ValueError(f"Unsupported resume file type. Allowed types: {allowed_values}")

    configured_path = _configured_resume_path(resume_variant, config)
    if configured_path is None:
        configured_path = resolve_project_path(f"data/resumes/{resume_variant}_resume{resume_extension}")

    target_path = configured_path.with_suffix(resume_extension)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    for candidate_path in _resume_candidate_paths(resume_variant, config):
        if candidate_path != target_path and candidate_path.exists():
            candidate_path.unlink()

    target_path.write_bytes(content)
    _load_resume_file.clear()
    return target_path


def _normalized_resume_extension(filename: str) -> str | None:
    extension = Path(filename).suffix.lower()
    if extension in ALLOWED_RESUME_EXTENSIONS:
        return extension
    return None


@st.cache_data(show_spinner=False)
def _load_resume_file(path_value: str) -> bytes:
    return Path(path_value).read_bytes()


def _resume_file_mime_type(path: Path) -> str:
    return RESUME_MIME_TYPES.get(path.suffix.lower(), "application/octet-stream")


def _resume_status_label(resume_variant: str, config: dict) -> str:
    resume_path = _resume_variant_path(resume_variant, config)
    if resume_path is None:
        return "not configured"
    if not resume_path.exists():
        return "missing file"
    return "available"


def _matches_topic_mentions(job: JobRecord, selected_topics: list[str]) -> bool:
    if not selected_topics:
        return True
    return any(_job_matches_topic_mention(job, topic_key) for topic_key in selected_topics)


def _job_matches_topic_mention(job: JobRecord, topic_key: str) -> bool:
    text = _topic_mention_text(job)
    if topic_key == "xr_ar_vr":
        return contains_term(text, XR_FILTER_TERMS)
    if topic_key == "autonomous_vehicles":
        return contains_term(text, AUTONOMOUS_VEHICLE_TERMS)
    if topic_key == "it_russian":
        return contains_term(text, RUSSIAN_LANGUAGE_TERMS) and contains_term(text, IT_RUSSIAN_TERMS)
    if topic_key == "ai_russian":
        return contains_term(text, RUSSIAN_LANGUAGE_TERMS) and contains_term(text, AI_RUSSIAN_TERMS)
    return False


def _topic_mention_text(job: JobRecord) -> str:
    return " ".join(
        part.strip()
        for part in [job.title, job.location, job.description, job.notes]
        if part and part.strip()
    )


def _matches_filter(value: str, selected_values: list[str]) -> bool:
    if not selected_values:
        return True
    return value in selected_values


def _matches_search(job: JobRecord, search_query: str) -> bool:
    if not search_query:
        return True
    searchable_text = " ".join(
        [
            job.company,
            job.title,
            job.location,
            job.fit_lane,
            job.resume_variant,
            job.board_name,
            job.notes,
        ]
    ).lower()
    return search_query in searchable_text


def _job_widget_key(prefix: str, job: JobRecord, index: int) -> str:
    stable_part = job.job_url or f"{job.company}-{job.title}-{index}"
    return f"{prefix}-{stable_part}"


if __name__ == "__main__":
    main()
