from __future__ import annotations

from typing import Any

import requests
from bs4 import BeautifulSoup

from ..models import JobRecord

GREENHOUSE_URL = "https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"


def fetch_greenhouse_jobs(
    board_token: str,
    max_jobs_per_board: int = 100,
) -> list[JobRecord]:
    url = GREENHOUSE_URL.format(board_token=board_token)
    response = requests.get(url, timeout=10)
    response.raise_for_status()

    payload = response.json()
    jobs = payload.get("jobs", [])
    limited_jobs = jobs[: max(0, max_jobs_per_board)]
    return [_normalize_greenhouse_job(job, board_token) for job in limited_jobs]


def _normalize_greenhouse_job(job_data: dict[str, Any], board_token: str) -> JobRecord:
    return JobRecord(
        id=str(job_data.get("id", "")),
        source="greenhouse",
        source_type="ats",
        board_name=board_token,
        company=_prettify_name(board_token),
        title=str(job_data.get("title", "")),
        location=_extract_location(job_data),
        description=_html_to_text(str(job_data.get("content", ""))),
        job_url=str(job_data.get("absolute_url", "")),
        apply_url=str(job_data.get("absolute_url", "")),
        posted_at=str(job_data.get("updated_at", "")),
        employment_type=_extract_employment_type(job_data),
        status="New",
    )


def _extract_location(job_data: dict[str, Any]) -> str:
    location = job_data.get("location") or {}
    if isinstance(location, dict):
        return str(location.get("name", ""))
    return ""


def _extract_employment_type(job_data: dict[str, Any]) -> str:
    metadata = job_data.get("metadata") or []
    for item in metadata:
        name = str(item.get("name", "")).lower()
        if name in {"employment type", "employment_type", "commitment", "type"}:
            value = item.get("value")
            if isinstance(value, dict):
                return str(value.get("name", ""))
            return str(value or "")
    return ""


def _html_to_text(value: str) -> str:
    if not value:
        return ""
    return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)


def _prettify_name(value: str) -> str:
    cleaned = value.replace("-", " ").replace("_", " ").strip()
    return " ".join(part.capitalize() for part in cleaned.split())
