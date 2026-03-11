from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "config.json"

REQUIRED_PATHS = [
    "search.titles_priority_high",
    "search.titles_priority_medium",
    "search.locations_include",
    "search.locations_exclude",
    "search.keywords_strong",
    "search.keywords_medium",
    "search.keywords_negative",
    "search.company_priority_high",
    "search.company_priority_medium",
    "sources.greenhouse_boards",
    "sources.lever_companies",
    "sources.manual_links_csv",
    "sources.enable_seed_discovery",
    "sources.max_jobs_per_board",
    "sources.skip_boards_after_failures",
    "sources.retry_failed_boards_after_days",
    "sources.use_allowlist_only",
    "sources.greenhouse_allowlist",
    "sources.lever_allowlist",
    "scoring.title_high_weight",
    "scoring.title_medium_weight",
    "scoring.keyword_strong_weight",
    "scoring.keyword_medium_weight",
    "scoring.keyword_negative_weight",
    "scoring.bay_area_weight",
    "scoring.remote_weight",
    "scoring.manual_qa_bonus",
    "scoring.automation_qa_bonus",
    "scoring.mobile_devices_bonus",
    "scoring.xr_bonus",
    "scoring.api_bonus",
    "scoring.duplicate_penalty",
    "scoring.minimum_score_to_export",
    "resumes.manual_qa.label",
    "resumes.automation_qa.label",
    "resumes.mobile_devices_qa.label",
    "resumes.xr_qa.label",
    "output.sqlite_path",
    "output.csv_path",
    "output.application_history_csv_path",
    "output.max_rows",
    "output.export_statuses",
    "output.export_only_unseen",
    "output.max_per_fit_lane",
]


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate the JSON config file."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as handle:
            config = json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in config file {path}: {exc}") from exc

    for required_path in REQUIRED_PATHS:
        _require_path(config, required_path)

    return config


def resolve_project_path(path_value: str | Path) -> Path:
    """Resolve a project-relative path against the project root."""
    path = Path(path_value)
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


def _require_path(config: dict[str, Any], dotted_path: str) -> None:
    current: Any = config
    for key in dotted_path.split("."):
        if not isinstance(current, dict) or key not in current:
            raise KeyError(f"Missing required config value: {dotted_path}")
        current = current[key]
