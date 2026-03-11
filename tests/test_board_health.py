from datetime import datetime, timedelta, timezone

from app.board_health import should_skip_board, update_board_failure


def test_unhealthy_boards_are_skipped_after_threshold(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    base_time = datetime(2026, 3, 10, tzinfo=timezone.utc)

    for day_offset in range(3):
        update_board_failure(
            db_path,
            "broken-board",
            "greenhouse",
            now=base_time + timedelta(days=day_offset),
        )

    assert should_skip_board(
        db_path,
        "broken-board",
        "greenhouse",
        skip_after_failures=3,
        retry_after_days=7,
        now=base_time + timedelta(days=3),
    )


def test_unhealthy_boards_retry_after_enough_days(tmp_path) -> None:
    db_path = tmp_path / "jobs.db"
    base_time = datetime(2026, 3, 10, tzinfo=timezone.utc)

    for day_offset in range(3):
        update_board_failure(
            db_path,
            "broken-board",
            "lever",
            now=base_time + timedelta(days=day_offset),
        )

    assert not should_skip_board(
        db_path,
        "broken-board",
        "lever",
        skip_after_failures=3,
        retry_after_days=7,
        now=base_time + timedelta(days=10),
    )
