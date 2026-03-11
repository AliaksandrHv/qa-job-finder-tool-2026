# Job Finder

Safe local Python job-finding assistant for QA roles. The pipeline pulls from public Greenhouse and Lever feeds, imports manual LinkedIn links from CSV, ranks jobs with deterministic scoring, stores them in SQLite, and exports a CSV digest.

## What it does
- Fetches jobs from public Greenhouse boards
- Fetches jobs from public Lever postings
- Optionally merges local discovery seed lists to widen ATS coverage
- Imports manual LinkedIn links from `data/manual_links.csv`
- Normalizes records into one `JobRecord` model
- Deduplicates by URL and by company plus title
- Scores jobs for Manual QA, Automation QA, Mobile/Devices, XR, and API fit
- Assigns a resume variant
- Generates deterministic tailored bullets and intro text
- Saves jobs to SQLite
- Exports top jobs to CSV
- Keeps review status and notes in SQLite across later runs

## Windows setup
1. Open PowerShell in the `job_finder` folder.
2. Create a virtual environment:

```powershell
py -3.11 -m venv .venv
```

3. Activate it:

```powershell
.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```powershell
pip install -r requirements.txt
```

5. Edit `config/config.json` if you want different seeds, weights, or output paths.
6. Copy `data/manual_links.example.csv` to `data/manual_links.csv`, then update it with your manual LinkedIn links.
7. Put your local resume files in `data/resumes/` or update the resume paths in `config/config.json`.
8. Adjust `output.export_statuses` or `output.export_only_unseen` if you want a narrower daily digest.
9. Set `sources.enable_seed_discovery` to `false` if you want to use only the boards listed directly in config.

## Run the project

```powershell
python -m app.main
```

The project writes:
- SQLite database to `data/jobs.db`
- CSV digest to `data/output/daily_digest.csv`

The default digest exports only `New` and `Saved` jobs, while keeping `Applied`, `Rejected`, and `Interview` records in SQLite.

## GitHub-safe local files
- `data/manual_links.csv`, `data/jobs.db`, and generated files in `data/output/` are intended to stay local and are gitignored.
- Safe examples are included in `data/manual_links.example.csv` and `data/output/daily_digest.example.csv`.

## Streamlit UI

Install Streamlit if needed:

```powershell
pip install streamlit
```

Run the local UI from the `job_finder` folder:

```powershell
streamlit run app/ui.py
```

The UI only reads and writes the SQLite database. It lets you:
- review jobs in a browser
- filter by status, role type, topic mentions, company, search text, and minimum score
- page through large result sets
- open job links
- download the recommended local resume file for a job when configured
- upload or replace local resume files from the sidebar
- update status directly in SQLite
- edit notes directly in SQLite
- view the existing analytics summaries

## Seed discovery
- Seed discovery is local-only and uses JSON files in `data/greenhouse_boards_seed.json` and `data/lever_companies_seed.json`.
- When `sources.enable_seed_discovery` is `true`, the pipeline merges config boards with these local seed lists and removes duplicates.
- To extend discovery, add more identifiers to either JSON file.
- To disable discovery, set `sources.enable_seed_discovery` to `false`.
- `sources.max_jobs_per_board` caps how many jobs are taken from any single board.

## Run tests

```powershell
python -m pytest
```

## Notes
- LinkedIn links are manual input only. No scraping or login automation is included.
- Public feed/network failures are handled gracefully. Failed sources return no jobs instead of stopping the run.
- `duplicate_penalty` is kept in config for future expansion, but v1 removes duplicates during dedupe instead of scoring them.
