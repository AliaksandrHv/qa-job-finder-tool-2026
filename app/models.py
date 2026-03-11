from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class JobRecord:
    id: str = ""
    source: str = ""
    source_type: str = ""
    board_name: str = ""
    company: str = ""
    title: str = ""
    location: str = ""
    description: str = ""
    job_url: str = ""
    apply_url: str = ""
    posted_at: str = ""
    employment_type: str = ""
    notes: str = ""
    score: int = 0
    score_summary: str = ""
    score_reasons: list[str] = field(default_factory=list)
    fit_lane: str = ""
    resume_variant: str = ""
    tailored_bullets: list[str] = field(default_factory=list)
    intro_paragraph: str = ""
    status: str = "New"
    status_updated_at: str = ""
    should_skip: bool = False

    def combined_text(self) -> str:
        return " ".join(
            part.strip()
            for part in [self.title, self.location, self.description]
            if part and part.strip()
        )

    @staticmethod
    def mergeable_fields() -> list[str]:
        return [
            "id",
            "source",
            "source_type",
            "board_name",
            "company",
            "title",
            "location",
            "description",
            "job_url",
            "apply_url",
            "posted_at",
            "employment_type",
            "notes",
            "score_summary",
            "fit_lane",
            "resume_variant",
            "intro_paragraph",
            "status_updated_at",
        ]
