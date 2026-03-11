from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests
from bs4 import BeautifulSoup

from ..models import JobRecord

LEVER_URL = "https://api.lever.co/v0/postings/{company_slug}?mode=json"


def fetch_lever_jobs(
    company_slug: str,
    max_jobs_per_board: int = 100,
) -> list[JobRecord]:
    url = LEVER_URL.format(company_slug=company_slug)
    response = requests.get(url, timeout=10)
    response.raise_for_status()

    payload = response.json()
    limited_jobs = payload[: max(0, max_jobs_per_board)]
    return [_normalize_lever_job(job, company_slug) for job in limited_jobs]


def _normalize_lever_job(job_data: dict[str, Any], company_slug: str) -> JobRecord:
    categories = job_data.get("categories") or {}
    description = job_data.get("descriptionPlain") or job_data.get("description") or ""
    return JobRecord(
        id=str(job_data.get("id", "")),
        source="lever",
        source_type="ats",
        board_name=company_slug,
        company=_prettify_name(company_slug),
        title=str(job_data.get("text", "")),
        location=str(categories.get("location", "")),
        description=_html_to_text(str(description)),
        job_url=str(job_data.get("hostedUrl", "")),
        apply_url=str(job_data.get("applyUrl", "")) or str(job_data.get("hostedUrl", "")),
        posted_at=_format_timestamp(job_data.get("createdAt")),
        employment_type=str(categories.get("commitment", "")),
        status="New",
    )


def _format_timestamp(value: Any) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc).isoformat()
    return str(value)


def _html_to_text(value: str) -> str:
    if not value:
        return ""
    return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)


def _prettify_name(value: str) -> str:
    cleaned = value.replace("-", " ").replace("_", " ").strip()
    return " ".join(part.capitalize() for part in cleaned.split())
