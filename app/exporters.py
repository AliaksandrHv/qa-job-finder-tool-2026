from __future__ import annotations

import csv
from pathlib import Path

from .models import JobRecord

CSV_COLUMNS = [
    "score",
    "status",
    "company",
    "title",
    "location",
    "source",
    "board_name",
    "fit_lane",
    "resume_variant",
    "job_url",
    "apply_url",
    "posted_at",
    "notes",
    "score_summary",
    "score_reasons",
    "tailored_bullets",
    "intro_paragraph",
]

APPLICATION_HISTORY_COLUMNS = [
    "status",
    "company",
    "title",
    "location",
    "source",
    "board_name",
    "fit_lane",
    "resume_variant",
    "job_url",
    "apply_url",
    "posted_at",
    "notes",
    "score",
    "score_summary",
]

APPLICATION_HISTORY_STATUS_ORDER = {
    "Applied": 0,
    "Interview": 1,
    "Rejected": 2,
    "Saved": 3,
}


def export_jobs_to_csv(
    jobs: list[JobRecord],
    csv_path: str | Path,
    max_rows: int,
    minimum_score: int,
    export_statuses: list[str] | None = None,
    export_only_unseen: bool = False,
    max_per_fit_lane: dict[str, int] | None = None,
) -> int:
    export_path = Path(csv_path)
    export_path.parent.mkdir(parents=True, exist_ok=True)
    ranked_jobs = filter_jobs_for_export(
        jobs,
        max_rows,
        minimum_score,
        export_statuses=export_statuses,
        export_only_unseen=export_only_unseen,
        max_per_fit_lane=max_per_fit_lane,
    )

    with export_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for job in ranked_jobs:
            writer.writerow(
                {
                    "score": job.score,
                    "status": job.status,
                    "company": job.company,
                    "title": job.title,
                    "location": job.location,
                    "source": job.source,
                    "board_name": job.board_name,
                    "fit_lane": job.fit_lane,
                    "resume_variant": job.resume_variant,
                    "job_url": job.job_url,
                    "apply_url": job.apply_url,
                    "posted_at": job.posted_at,
                    "notes": job.notes,
                    "score_summary": job.score_summary,
                    "score_reasons": " | ".join(job.score_reasons),
                    "tailored_bullets": " | ".join(job.tailored_bullets),
                    "intro_paragraph": job.intro_paragraph,
                }
            )

    return len(ranked_jobs)


def filter_jobs_for_export(
    jobs: list[JobRecord],
    max_rows: int,
    minimum_score: int,
    export_statuses: list[str] | None = None,
    export_only_unseen: bool = False,
    max_per_fit_lane: dict[str, int] | None = None,
) -> list[JobRecord]:
    allowed_statuses = {
        (status or "").strip().lower()
        for status in (export_statuses or ["New", "Saved"])
        if (status or "").strip()
    }
    exportable_jobs = [
        job
        for job in jobs
        if not job.should_skip
        and job.score >= minimum_score
        and _is_export_status(job.status, allowed_statuses, export_only_unseen)
    ]
    ranked_jobs = sorted(
        exportable_jobs,
        key=lambda job: (job.should_skip, -job.score, job.company.lower()),
    )
    capped_jobs = _apply_fit_lane_caps(ranked_jobs, max_per_fit_lane)
    return capped_jobs[:max_rows]


def export_application_history_to_csv(
    jobs: list[JobRecord],
    csv_path: str | Path,
) -> int:
    export_path = Path(csv_path)
    export_path.parent.mkdir(parents=True, exist_ok=True)

    history_jobs = [
        job
        for job in jobs
        if _normalize_status(job.status) in {
            status.lower() for status in APPLICATION_HISTORY_STATUS_ORDER
        }
    ]
    history_jobs.sort(
        key=lambda job: (
            APPLICATION_HISTORY_STATUS_ORDER.get(_canonical_status(job.status), 999),
            job.company.lower(),
            -job.score,
            job.title.lower(),
        )
    )

    with export_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=APPLICATION_HISTORY_COLUMNS)
        writer.writeheader()
        for job in history_jobs:
            writer.writerow(
                {
                    "status": job.status,
                    "company": job.company,
                    "title": job.title,
                    "location": job.location,
                    "source": job.source,
                    "board_name": job.board_name,
                    "fit_lane": job.fit_lane,
                    "resume_variant": job.resume_variant,
                    "job_url": job.job_url,
                    "apply_url": job.apply_url,
                    "posted_at": job.posted_at,
                    "notes": job.notes,
                    "score": job.score,
                    "score_summary": job.score_summary,
                }
            )

    return len(history_jobs)


def _is_export_status(
    status: str,
    allowed_statuses: set[str],
    export_only_unseen: bool,
) -> bool:
    normalized_status = (status or "New").strip().lower() or "new"
    if export_only_unseen:
        return normalized_status == "new"
    return normalized_status in allowed_statuses


def _apply_fit_lane_caps(
    jobs: list[JobRecord],
    max_per_fit_lane: dict[str, int] | None,
) -> list[JobRecord]:
    if not max_per_fit_lane:
        return jobs

    lane_limits = {
        (lane or "").strip().lower(): limit
        for lane, limit in max_per_fit_lane.items()
    }
    lane_counts: dict[str, int] = {}
    capped_jobs: list[JobRecord] = []

    for job in jobs:
        lane_key = (job.fit_lane or "weak_match").strip().lower() or "weak_match"
        limit = lane_limits.get(lane_key)
        if limit is not None and limit <= 0:
            continue
        current_count = lane_counts.get(lane_key, 0)
        if limit is not None and current_count >= limit:
            continue
        lane_counts[lane_key] = current_count + 1
        capped_jobs.append(job)

    return capped_jobs


def _normalize_status(status: str) -> str:
    return (status or "New").strip().lower() or "new"


def _canonical_status(status: str) -> str:
    normalized_status = _normalize_status(status)
    for candidate in APPLICATION_HISTORY_STATUS_ORDER:
        if candidate.lower() == normalized_status:
            return candidate
    return (status or "New").strip() or "New"
