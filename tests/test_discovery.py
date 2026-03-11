from app.main import resolve_source_targets
from app.sources.discovery import (
    discover_greenhouse_boards,
    discover_lever_companies,
    merge_identifiers,
)
from app.sources.greenhouse import fetch_greenhouse_jobs
from app.sources.lever import fetch_lever_jobs


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return self._payload


def test_discovery_returns_list() -> None:
    assert isinstance(discover_greenhouse_boards(), list)
    assert isinstance(discover_lever_companies(), list)


def test_board_lists_merge_correctly() -> None:
    merged = merge_identifiers(["roblox", "verkada"], ["openai", "mistral"], True)

    assert merged == ["roblox", "verkada", "openai", "mistral"]


def test_duplicate_boards_removed() -> None:
    merged = merge_identifiers(["roblox", "verkada"], ["ROBLOX", "mistral"], True)

    assert merged == ["roblox", "verkada", "mistral"]


def test_seed_discovery_disabled_works() -> None:
    merged = merge_identifiers(["roblox", "verkada"], ["openai", "mistral"], False)

    assert merged == ["roblox", "verkada"]


def test_greenhouse_fetch_limit_respected(monkeypatch) -> None:
    payload = {
        "jobs": [
            {"id": 1, "title": "QA Engineer", "location": {"name": "Remote"}},
            {"id": 2, "title": "QA Analyst", "location": {"name": "Remote"}},
            {"id": 3, "title": "QA Tester", "location": {"name": "Remote"}},
        ]
    }
    monkeypatch.setattr(
        "app.sources.greenhouse.requests.get",
        lambda *args, **kwargs: _FakeResponse(payload),
    )

    jobs = fetch_greenhouse_jobs("roblox", max_jobs_per_board=2)

    assert len(jobs) == 2
    assert jobs[0].board_name == "roblox"


def test_lever_fetch_limit_respected(monkeypatch) -> None:
    payload = [
        {"id": 1, "text": "QA Engineer", "categories": {"location": "Remote"}},
        {"id": 2, "text": "QA Analyst", "categories": {"location": "Remote"}},
        {"id": 3, "text": "QA Tester", "categories": {"location": "Remote"}},
    ]
    monkeypatch.setattr(
        "app.sources.lever.requests.get",
        lambda *args, **kwargs: _FakeResponse(payload),
    )

    jobs = fetch_lever_jobs("teleo", max_jobs_per_board=2)

    assert len(jobs) == 2
    assert jobs[0].board_name == "teleo"


def test_allowlist_only_mode_works() -> None:
    config = {
        "sources": {
            "use_allowlist_only": True,
            "greenhouse_allowlist": ["verkada", "roblox", "VERKADA"],
            "lever_allowlist": ["teleo", "mistral", "teleo"],
            "greenhouse_boards": ["should-not-be-used"],
            "lever_companies": ["should-not-be-used"],
            "enable_seed_discovery": True,
        }
    }

    greenhouse_boards, lever_companies = resolve_source_targets(config)

    assert greenhouse_boards == ["verkada", "roblox"]
    assert lever_companies == ["teleo", "mistral"]
