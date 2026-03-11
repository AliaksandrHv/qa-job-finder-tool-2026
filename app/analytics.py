from __future__ import annotations

from collections import Counter

from .models import JobRecord

STATUS_ORDER = ["Applied", "Interview", "Rejected", "Saved", "New"]
APPLIED_STATUSES = {"Applied"}


def summarize_status_counts(jobs: list[JobRecord]) -> dict[str, int]:
    counts = Counter(_normalize_status(job.status) for job in jobs)
    ordered_statuses = [status for status in STATUS_ORDER if counts.get(status, 0)]
    ordered_statuses.extend(
        sorted(status for status in counts if status not in STATUS_ORDER)
    )
    return {status: counts[status] for status in ordered_statuses}


def summarize_jobs_by_fit_lane(
    jobs: list[JobRecord],
    statuses: set[str] | None = None,
) -> dict[str, int]:
    return _summarize_grouped_counts(
        jobs,
        key_builder=lambda job: (job.fit_lane or "unknown").strip() or "unknown",
        statuses=statuses,
    )


def summarize_jobs_by_board(
    jobs: list[JobRecord],
    statuses: set[str] | None = None,
) -> dict[str, int]:
    return _summarize_grouped_counts(
        jobs,
        key_builder=lambda job: (job.board_name or "unknown").strip() or "unknown",
        statuses=statuses,
    )


def summarize_jobs_by_company(
    jobs: list[JobRecord],
    statuses: set[str] | None = None,
) -> dict[str, int]:
    return _summarize_grouped_counts(
        jobs,
        key_builder=lambda job: (job.company or "unknown").strip() or "unknown",
        statuses=statuses,
    )


def summarize_applications_by_fit_lane(jobs: list[JobRecord]) -> dict[str, int]:
    return summarize_jobs_by_fit_lane(jobs, statuses=APPLIED_STATUSES)


def summarize_applications_by_board(jobs: list[JobRecord]) -> dict[str, int]:
    return summarize_jobs_by_board(jobs, statuses=APPLIED_STATUSES)


def summarize_applications_by_company(jobs: list[JobRecord]) -> dict[str, int]:
    return summarize_jobs_by_company(jobs, statuses=APPLIED_STATUSES)


def summarize_conversion_rates(jobs: list[JobRecord]) -> dict[str, float | int]:
    status_counts = summarize_status_counts(jobs)
    exported_candidates = len(jobs)
    applied = status_counts.get("Applied", 0)
    interview = status_counts.get("Interview", 0)
    saved = status_counts.get("Saved", 0)
    rejected = status_counts.get("Rejected", 0)

    return {
        "exported_candidates": exported_candidates,
        "applied": applied,
        "interview": interview,
        "saved": saved,
        "rejected": rejected,
        "applied_per_exported": _safe_divide(applied, exported_candidates),
        "interview_per_applied": _safe_divide(interview, applied),
        "saved_per_exported": _safe_divide(saved, exported_candidates),
    }


def _summarize_grouped_counts(
    jobs: list[JobRecord],
    key_builder,
    statuses: set[str] | None = None,
) -> dict[str, int]:
    filtered_jobs = _filter_jobs_by_status(jobs, statuses)
    counts = Counter(key_builder(job) for job in filtered_jobs)
    return {
        key: count
        for key, count in sorted(counts.items(), key=lambda item: (-item[1], item[0].lower()))
    }


def _filter_jobs_by_status(
    jobs: list[JobRecord],
    statuses: set[str] | None,
) -> list[JobRecord]:
    if not statuses:
        return list(jobs)

    normalized_statuses = {_normalize_status(status) for status in statuses}
    return [
        job
        for job in jobs
        if _normalize_status(job.status) in normalized_statuses
    ]


def _normalize_status(value: str | None) -> str:
    normalized = (value or "New").strip().lower() or "new"
    for candidate in STATUS_ORDER:
        if candidate.lower() == normalized:
            return candidate
    return normalized.title()


def _safe_divide(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return numerator / denominator
