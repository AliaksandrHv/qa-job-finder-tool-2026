from __future__ import annotations

from copy import deepcopy
from typing import Callable

from .models import JobRecord


def dedupe_jobs(jobs: list[JobRecord]) -> list[JobRecord]:
    """Deduplicate by URL, then by company-title-location, then by company-title."""
    deduped_by_url = _dedupe_by_key(jobs, lambda job: _normalize_url(job.job_url))
    deduped_by_location = _dedupe_by_key(
        deduped_by_url,
        lambda job: _company_title_location_key(job.company, job.title, job.location),
    )
    return _dedupe_by_key(
        deduped_by_location,
        lambda job: _company_title_key(job.company, job.title),
    )


def _dedupe_by_key(
    jobs: list[JobRecord],
    key_builder: Callable[[JobRecord], str],
) -> list[JobRecord]:
    kept_jobs: list[JobRecord] = []
    key_to_index: dict[str, int] = {}

    for job in jobs:
        key = key_builder(job)
        if not key:
            kept_jobs.append(job)
            continue

        if key not in key_to_index:
            key_to_index[key] = len(kept_jobs)
            kept_jobs.append(job)
            continue

        existing_index = key_to_index[key]
        kept_jobs[existing_index] = _merge_jobs(kept_jobs[existing_index], job)

    return kept_jobs


def _merge_jobs(first: JobRecord, second: JobRecord) -> JobRecord:
    primary, secondary = _preferred_job(first, second), _other_job(first, second)
    merged = deepcopy(primary)

    for field_name in JobRecord.mergeable_fields():
        if not getattr(merged, field_name) and getattr(secondary, field_name):
            setattr(merged, field_name, getattr(secondary, field_name))

    merged.score = max(first.score, second.score)
    merged.should_skip = first.should_skip or second.should_skip
    if merged.status == "New" and secondary.status != "New":
        merged.status = secondary.status
    merged.score_reasons = _merge_lists(first.score_reasons, second.score_reasons)
    merged.tailored_bullets = _merge_lists(first.tailored_bullets, second.tailored_bullets)
    return merged


def _preferred_job(first: JobRecord, second: JobRecord) -> JobRecord:
    if _job_rank(second) > _job_rank(first):
        return second
    return first


def _other_job(first: JobRecord, second: JobRecord) -> JobRecord:
    if _preferred_job(first, second) is first:
        return second
    return first


def _merge_lists(first: list[str], second: list[str]) -> list[str]:
    return list(dict.fromkeys([*first, *second]))


def _normalize_url(url: str) -> str:
    return url.strip().lower()


def _company_title_key(company: str, title: str) -> str:
    normalized_company = _normalize_text(company)
    normalized_title = _normalize_text(title)
    if not normalized_company or not normalized_title:
        return ""
    return f"{normalized_company}|{normalized_title}"


def _company_title_location_key(company: str, title: str, location: str) -> str:
    normalized_company = _normalize_text(company)
    normalized_title = _normalize_text(title)
    normalized_location = _normalize_text(location)
    if not normalized_company or not normalized_title or not normalized_location:
        return ""
    return f"{normalized_company}|{normalized_title}|{normalized_location}"


def _normalize_text(value: str) -> str:
    return " ".join(value.lower().split())


def _job_rank(job: JobRecord) -> tuple[int, int, int]:
    return (
        len(job.description.strip()),
        int(bool(job.apply_url.strip())),
        _completeness_score(job),
    )


def _completeness_score(job: JobRecord) -> int:
    parts = [job.company.strip(), job.title.strip(), job.location.strip()]
    return sum(len(part) for part in parts) + sum(1 for part in parts if part)
