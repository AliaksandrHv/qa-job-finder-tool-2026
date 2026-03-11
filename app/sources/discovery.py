from __future__ import annotations

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


def discover_greenhouse_boards() -> list[str]:
    return _load_identifiers("greenhouse_boards_seed.json")


def discover_lever_companies() -> list[str]:
    return _load_identifiers("lever_companies_seed.json")


def merge_identifiers(
    configured_identifiers: list[str],
    discovered_identifiers: list[str],
    enable_discovery: bool,
) -> list[str]:
    identifiers = configured_identifiers if not enable_discovery else [
        *configured_identifiers,
        *discovered_identifiers,
    ]
    return _dedupe_identifiers(identifiers)


def _load_identifiers(filename: str) -> list[str]:
    path = DATA_DIR / filename
    if not path.exists():
        print(f"Warning: discovery seed file not found: {path}")
        return []

    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    if not isinstance(payload, list):
        raise ValueError(f"Discovery seed file must contain a JSON list: {path}")

    identifiers = [str(item).strip() for item in payload if str(item).strip()]
    return _dedupe_identifiers(identifiers)


def _dedupe_identifiers(identifiers: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for identifier in identifiers:
        key = identifier.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(identifier.strip())
    return deduped
