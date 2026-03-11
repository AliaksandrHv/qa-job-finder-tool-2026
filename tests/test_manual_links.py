from app.sources.manual_links import load_manual_links


def test_board_name_is_stored_on_imported_jobs(tmp_path) -> None:
    csv_path = tmp_path / "manual_links.csv"
    csv_path.write_text(
        (
            "company,title,location,job_url,notes,status,found_date\n"
            "Meta,QA Engineer,Sunnyvale,https://example.com/job,Device role,New,2026-03-09\n"
        ),
        encoding="utf-8",
    )

    jobs = load_manual_links(csv_path)

    assert len(jobs) == 1
    assert jobs[0].board_name == "manual_linkedin"
