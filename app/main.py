from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from .analytics import (
    summarize_applications_by_board,
    summarize_applications_by_company,
    summarize_applications_by_fit_lane,
    summarize_conversion_rates,
    summarize_jobs_by_fit_lane,
    summarize_status_counts,
)
from .board_health import should_skip_board, update_board_failure, update_board_success
from .config import load_config, resolve_project_path
from .dedupe import dedupe_jobs
from .exporters import (
    export_application_history_to_csv,
    export_jobs_to_csv,
    filter_jobs_for_export,
)
from .models import JobRecord
from .scoring import assign_resume_variant, compute_posted_age_days, score_job
from .sources.discovery import (
    discover_greenhouse_boards,
    discover_lever_companies,
    merge_identifiers,
)
from .sources.greenhouse import fetch_greenhouse_jobs
from .sources.lever import fetch_lever_jobs
from .sources.manual_links import load_manual_links
from .storage import load_all_jobs, save_jobs
from .tailoring import generate_intro_paragraph, generate_tailored_bullets


def main() -> None:
    config = load_config()
    sqlite_path = resolve_project_path(config["output"]["sqlite_path"])

    greenhouse_boards, lever_companies = resolve_source_targets(config)
    greenhouse_jobs, greenhouse_coverage = _fetch_greenhouse_boards(
        greenhouse_boards,
        max_jobs_per_board=config["sources"]["max_jobs_per_board"],
        sqlite_path=sqlite_path,
        skip_after_failures=config["sources"]["skip_boards_after_failures"],
        retry_failed_boards_after_days=config["sources"]["retry_failed_boards_after_days"],
    )
    lever_jobs, lever_coverage = _fetch_lever_companies(
        lever_companies,
        max_jobs_per_board=config["sources"]["max_jobs_per_board"],
        sqlite_path=sqlite_path,
        skip_after_failures=config["sources"]["skip_boards_after_failures"],
        retry_failed_boards_after_days=config["sources"]["retry_failed_boards_after_days"],
    )

    manual_jobs = load_manual_links(
        resolve_project_path(config["sources"]["manual_links_csv"])
    )
    _print_fetch_coverage(greenhouse_coverage, lever_coverage, manual_jobs)

    all_jobs = [*greenhouse_jobs, *lever_jobs, *manual_jobs]
    deduped_jobs = dedupe_jobs(all_jobs)

    for job in deduped_jobs:
        score_job(job, config)
        job.resume_variant = assign_resume_variant(job)
        job.tailored_bullets = generate_tailored_bullets(job)
        job.intro_paragraph = generate_intro_paragraph(job)

    minimum_score = config["scoring"]["minimum_score_to_export"]
    max_rows = config["output"]["max_rows"]
    export_statuses = config["output"]["export_statuses"]
    export_only_unseen = config["output"]["export_only_unseen"]
    max_per_fit_lane = config["output"]["max_per_fit_lane"]
    csv_path = resolve_project_path(config["output"]["csv_path"])
    application_history_csv_path = resolve_project_path(
        config["output"]["application_history_csv_path"]
    )

    save_jobs(deduped_jobs, sqlite_path)
    stored_jobs = load_all_jobs(sqlite_path)
    exported_jobs = filter_jobs_for_export(
        deduped_jobs,
        max_rows=max_rows,
        minimum_score=minimum_score,
        export_statuses=export_statuses,
        export_only_unseen=export_only_unseen,
        max_per_fit_lane=max_per_fit_lane,
    )
    total_exported = export_jobs_to_csv(
        deduped_jobs,
        csv_path,
        max_rows=max_rows,
        minimum_score=minimum_score,
        export_statuses=export_statuses,
        export_only_unseen=export_only_unseen,
        max_per_fit_lane=max_per_fit_lane,
    )
    application_history_count = export_application_history_to_csv(
        stored_jobs,
        application_history_csv_path,
    )

    print(f"Total fetched: {len(all_jobs)}")
    print(f"Total deduped: {len(deduped_jobs)}")
    print(f"Total skipped: {sum(1 for job in deduped_jobs if job.should_skip)}")
    print(f"Total exported: {total_exported}")
    _print_counter("Counts by source", Counter(job.source for job in deduped_jobs))
    _print_counter(
        "Counts by fit_lane among exported jobs",
        Counter(job.fit_lane for job in exported_jobs),
    )
    _print_counter(
        "Counts by status among all deduped jobs",
        Counter((job.status or "New") for job in deduped_jobs),
    )
    _print_top_companies(exported_jobs)
    print(f"Recent exported jobs (<= 7 days): {_count_recent_jobs(exported_jobs)}")
    _print_top_boards_by_fetched_jobs(greenhouse_coverage, lever_coverage, manual_jobs)
    _print_top_boards_by_exported_jobs(exported_jobs)
    print(f"Application history rows exported: {application_history_count}")
    _print_application_analytics(stored_jobs, minimum_score)


def resolve_source_targets(config: dict[str, Any]) -> tuple[list[str], list[str]]:
    sources = config["sources"]
    if sources["use_allowlist_only"]:
        return (
            merge_identifiers(sources["greenhouse_allowlist"], [], enable_discovery=False),
            merge_identifiers(sources["lever_allowlist"], [], enable_discovery=False),
        )

    greenhouse_boards = merge_identifiers(
        sources["greenhouse_boards"],
        discover_greenhouse_boards(),
        sources["enable_seed_discovery"],
    )
    lever_companies = merge_identifiers(
        sources["lever_companies"],
        discover_lever_companies(),
        sources["enable_seed_discovery"],
    )
    return greenhouse_boards, lever_companies


def _print_counter(title: str, counts: Counter[str]) -> None:
    print(title + ":")
    for key, count in sorted(counts.items()):
        print(f"  {key}: {count}")


def _print_top_companies(jobs: list[JobRecord]) -> None:
    company_counts = Counter(job.company for job in jobs if job.company)
    print("Top 10 companies by exported job count:")
    for company, count in sorted(
        company_counts.items(),
        key=lambda item: (-item[1], item[0].lower()),
    )[:10]:
        print(f"  {company}: {count}")


def _count_recent_jobs(jobs: list[JobRecord]) -> int:
    return sum(
        1
        for job in jobs
        if (age_days := compute_posted_age_days(job.posted_at)) is not None and age_days <= 7
    )


def _fetch_greenhouse_boards(
    board_tokens: list[str],
    max_jobs_per_board: int,
    sqlite_path: Path,
    skip_after_failures: int,
    retry_failed_boards_after_days: int,
) -> tuple[list[JobRecord], dict[str, Any]]:
    return _fetch_boards(
        board_tokens,
        board_type="greenhouse",
        max_jobs_per_board=max_jobs_per_board,
        sqlite_path=sqlite_path,
        skip_after_failures=skip_after_failures,
        retry_failed_boards_after_days=retry_failed_boards_after_days,
        fetcher=fetch_greenhouse_jobs,
        progress_label="Fetching Greenhouse boards",
    )


def _fetch_lever_companies(
    company_slugs: list[str],
    max_jobs_per_board: int,
    sqlite_path: Path,
    skip_after_failures: int,
    retry_failed_boards_after_days: int,
) -> tuple[list[JobRecord], dict[str, Any]]:
    return _fetch_boards(
        company_slugs,
        board_type="lever",
        max_jobs_per_board=max_jobs_per_board,
        sqlite_path=sqlite_path,
        skip_after_failures=skip_after_failures,
        retry_failed_boards_after_days=retry_failed_boards_after_days,
        fetcher=fetch_lever_jobs,
        progress_label="Fetching Lever companies",
    )


def _fetch_boards(
    identifiers: list[str],
    board_type: str,
    max_jobs_per_board: int,
    sqlite_path: Path,
    skip_after_failures: int,
    retry_failed_boards_after_days: int,
    fetcher: Any,
    progress_label: str,
) -> tuple[list[JobRecord], dict[str, Any]]:
    jobs: list[JobRecord] = []
    coverage: dict[str, Any] = {
        "attempted": 0,
        "successful": 0,
        "failed": 0,
        "skipped": 0,
        "jobs": 0,
        "jobs_by_board": {},
    }

    for index, identifier in enumerate(identifiers, start=1):
        if should_skip_board(
            sqlite_path,
            identifier,
            board_type,
            skip_after_failures=skip_after_failures,
            retry_after_days=retry_failed_boards_after_days,
        ):
            coverage["skipped"] += 1
            print(f"Skipping unhealthy board: {identifier}")
            continue

        coverage["attempted"] += 1
        try:
            board_jobs = fetcher(identifier, max_jobs_per_board=max_jobs_per_board)
        except Exception as exc:
            coverage["failed"] += 1
            update_board_failure(sqlite_path, identifier, board_type)
            print(f"Board fetch failed: {identifier} ({exc})")
            continue

        coverage["successful"] += 1
        coverage["jobs"] += len(board_jobs)
        coverage["jobs_by_board"][identifier] = len(board_jobs)
        jobs.extend(board_jobs)
        update_board_success(sqlite_path, identifier, board_type, len(board_jobs))
        print(
            f"{progress_label}: {index}/{len(identifiers)} - "
            f"{identifier} -> {len(board_jobs)} jobs"
        )

    return jobs, coverage


def _print_fetch_coverage(
    greenhouse_coverage: dict[str, Any],
    lever_coverage: dict[str, Any],
    manual_jobs: list[JobRecord],
) -> None:
    boards_attempted = int(greenhouse_coverage["attempted"]) + int(lever_coverage["attempted"])
    boards_successful = int(greenhouse_coverage["successful"]) + int(lever_coverage["successful"])
    boards_failed = int(greenhouse_coverage["failed"]) + int(lever_coverage["failed"])
    skipped_unhealthy = int(greenhouse_coverage["skipped"]) + int(lever_coverage["skipped"])

    print("Fetch coverage summary:")
    print(f"  boards_attempted: {boards_attempted}")
    print(f"  boards_successful: {boards_successful}")
    print(f"  boards_failed: {boards_failed}")
    print(f"  skipped_unhealthy_boards: {skipped_unhealthy}")
    print("  jobs_by_board_type:")
    print(f"    greenhouse: {greenhouse_coverage.get('jobs', 0)}")
    print(f"    lever: {lever_coverage.get('jobs', 0)}")
    print(f"    manual: {len(manual_jobs)}")


def _print_top_boards_by_fetched_jobs(
    greenhouse_coverage: dict[str, Any],
    lever_coverage: dict[str, Any],
    manual_jobs: list[JobRecord],
) -> None:
    board_counts = Counter()
    board_counts.update(greenhouse_coverage.get("jobs_by_board", {}))
    board_counts.update(lever_coverage.get("jobs_by_board", {}))
    board_counts["manual_linkedin"] = len(manual_jobs)

    print("Top 10 boards by fetched job count:")
    for board_name, count in sorted(
        board_counts.items(),
        key=lambda item: (-item[1], item[0].lower()),
    )[:10]:
        print(f"  {board_name}: {count}")


def _print_top_boards_by_exported_jobs(exported_jobs: list[JobRecord]) -> None:
    board_counts = Counter(job.board_name for job in exported_jobs if job.board_name)
    print("Top 10 boards by exported job count:")
    for board_name, count in sorted(
        board_counts.items(),
        key=lambda item: (-item[1], item[0].lower()),
    )[:10]:
        print(f"  {board_name}: {count}")


def _print_application_analytics(
    jobs: list[JobRecord],
    minimum_score: int,
) -> None:
    export_candidate_jobs = [
        job for job in jobs if not job.should_skip and job.score >= minimum_score
    ]
    status_counts = summarize_status_counts(jobs)
    applied_by_fit_lane = summarize_applications_by_fit_lane(jobs)
    applied_by_board = summarize_applications_by_board(jobs)
    applied_by_company = summarize_applications_by_company(jobs)
    interview_by_fit_lane = summarize_jobs_by_fit_lane(jobs, statuses={"Interview"})
    conversion_rates = summarize_conversion_rates(export_candidate_jobs)

    print("=== Application Analytics ===")
    _print_mapping("Status counts", status_counts)
    _print_mapping("Applied jobs by fit lane", applied_by_fit_lane)
    _print_mapping("Applied jobs by board", applied_by_board)
    _print_mapping("Applied jobs by company", applied_by_company)
    _print_mapping("Interview jobs by fit lane", interview_by_fit_lane)
    _print_mapping(
        "Top 10 companies by total applied count",
        _take_top_counts(applied_by_company, 10),
    )
    _print_mapping(
        "Top 10 boards by total applied count",
        _take_top_counts(applied_by_board, 10),
    )
    print("Conversion rates:")
    print(
        "  Applied / exported: "
        f"{conversion_rates['applied_per_exported']:.2f} "
        f"({conversion_rates['applied']}/{conversion_rates['exported_candidates']})"
    )
    print(
        "  Interview / applied: "
        f"{conversion_rates['interview_per_applied']:.2f} "
        f"({conversion_rates['interview']}/{conversion_rates['applied']})"
    )
    print(
        "  Saved / exported: "
        f"{conversion_rates['saved_per_exported']:.2f} "
        f"({conversion_rates['saved']}/{conversion_rates['exported_candidates']})"
    )


def _print_mapping(title: str, counts: dict[str, int]) -> None:
    print(title + ":")
    if not counts:
        print("  none")
        return
    for key, count in counts.items():
        print(f"  {key}: {count}")


def _take_top_counts(counts: dict[str, int], limit: int) -> dict[str, int]:
    return dict(list(counts.items())[: max(limit, 0)])


if __name__ == "__main__":
    main()
