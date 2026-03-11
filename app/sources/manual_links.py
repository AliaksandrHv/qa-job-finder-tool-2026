from __future__ import annotations

import csv
from pathlib import Path

from ..models import JobRecord


def load_manual_links(csv_path: str | Path) -> list[JobRecord]:
    path = Path(csv_path)
    if not path.exists():
        print(f"Warning: manual links CSV not found: {path}")
        return []

    jobs: list[JobRecord] = []
    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row_number, row in enumerate(reader, start=1):
            job_url = (row.get("job_url") or "").strip()
            if not job_url:
                continue

            jobs.append(
                JobRecord(
                    id=f"manual-{row_number}",
                    source="manual_linkedin",
                    source_type="manual",
                    board_name="manual_linkedin",
                    company=(row.get("company") or "").strip(),
                    title=(row.get("title") or "").strip(),
                    location=(row.get("location") or "").strip(),
                    description=(row.get("notes") or "").strip(),
                    notes=(row.get("notes") or "").strip(),
                    job_url=job_url,
                    apply_url=job_url,
                    posted_at=(row.get("found_date") or "").strip(),
                    employment_type="",
                    status=(row.get("status") or "New").strip() or "New",
                )
            )

    return jobs
