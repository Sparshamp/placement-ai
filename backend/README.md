# Backend

Single FastAPI process on **port 8001**. Whisper STT is a second process on **port 8000**.

## Layout

```
backend/
├── app/main.py
├── app/shared/           # auth, JWT, Postgres engine, MinIO
├── app/features/
│   ├── adaptive_aptitude/
│   ├── interview_simulation/
│   ├── job_recommendation/
│   └── dashboard/
├── scripts/              # ingest, mappings, experiments
├── docker-compose.yml
├── whisper_server.py
└── .env.example
```

Run backend commands from `backend/` with its virtual environment active. The
root [README](../README.md) is the authoritative fresh-install and full data
pipeline guide; this file is the backend operations reference.

## Environment

Copy `.env.example` to `.env`. Important variables:

| Variable | Purpose |
|---|---|
| `POSTGRES_*` | Adaptive + auth + dashboard. Host port is usually `5434`. |
| `MINIO_*` | Question images (`MINIO_BUCKET`) and student resumes (`MINIO_RESUME_BUCKET`) |
| `QUESTIONS_*` | Paths to cleaned JSON + image folder for ingest |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Job recommendation LLM calls; interview settings are constants in `interview_simulation/config.py` |
| `JOB_INGEST_MAX` | Cap job CSV rows on first Chroma build |
| `TAILORED_RESUME_MODEL`, `SKILL_GAP_MODEL` | Default to the Ollama model name |

## Start infrastructure

```bash
docker compose up -d
```

Then apply `schema_extended.sql`, `schema_auth.sql`, and
`schema_dashboard.sql`, and load the question bank. Follow the exact order in
[Create the database and storage](../README.md#4-create-the-database-and-storage)
and [Build the aptitude question bank](../README.md#5-build-the-aptitude-question-bank).

## Start the API

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Interview STT:

```bash
uvicorn whisper_server:app --port 8000
```

## Scripts

Run from `backend/` with the virtual environment active. Most data scripts load
`backend/.env` themselves; the full pipeline's optional `psql` schema step reads
connection settings from the process environment. The root setup uses
`--skip-schema` after applying the schema through Docker, avoiding that shell
environment requirement.

| Script | When to run |
|---|---|
| `scripts/run_full_pipeline.py --skip-schema` | Fresh setup after applying SQL, and after every question JSON change: sync exact question set, rebuild/validate maps, derive concepts and DAG |
| `scripts/ingest_questions.py` | Run after the full pipeline to upload referenced images to MinIO and attach their object keys; safe to rerun |
| `scripts/sync_ingest_questions.py` | Internal full-sync step used by `run_full_pipeline.py`; removes source-deleted questions unless response foreign keys prevent deletion |
| `scripts/build_canonical_mapping.py` | Regenerates canonical-subject report JSON |
| `scripts/build_practice_category_mapping.py` | Regenerates the 5 practice-category buckets |
| `scripts/validate_mapping_files.py` | Fails if the two mapping files disagree |
| `scripts/apply_canonical_mapping.py` | Writes lookup tables + `concepts` + heuristic DAG edges |
| `scripts/load_manual_prereq_edges.py` | Load expert-reviewed prerequisite edges |
| `scripts/audit_dataset.py` / `export_review_issues.py` / `reaudit_and_repair_questions.py` | Dataset QA |
| `scripts/repair_duplicate_generic_mappings.py` | Cleanup if generic subject maps duplicated |
| `scripts/check_bkt_param_coverage.py` | Which subjects lack BKT params |
| `scripts/sweep_bkt_params.py` | Grid-search BKT params; currently blocked because `backend/experiments/` is not present in this checkout |
| `scripts/run_experiments.py` | Algorithm comparison; currently blocked because `backend/experiments/` is not present in this checkout |
| `scripts/generate_report.py` | CSV / Markdown / PNG from logged `experiment_runs`; requires experiment results plus `matplotlib` and `tabulate` |
| `scripts/migrate_sqlite_to_postgres.py` | One-off legacy SQLite → Postgres |
| `python -m app.features.job_recommendation.ingest_jobs` | Build jobs Chroma index |

Pipeline usage (apply `schema_extended.sql` first; this command then rebuilds all derived data):

```bash
python scripts/run_full_pipeline.py
# If psql is unavailable, after manually applying schema_extended.sql:
python scripts/run_full_pipeline.py --skip-schema
```

Run `run_full_pipeline.py` before `ingest_questions.py`: full sync can replace
image object keys from source JSON, and the ingestion command uploads the image
files and restores those keys. The pipeline does not upload image files.

Question-bank source files are:

- `app/features/adaptive_aptitude/data/questions_clean.json`
- `app/features/adaptive_aptitude/data/questions_with_image.json`

The image directory is configured by `QUESTION_IMAGES_DIR` in `.env`. A missing
referenced image is reported and does not erase an existing MinIO key, but it
cannot be uploaded on a clean database until the file is available.

## Auth

`schema_extended.sql` creates the base `students` table used by adaptive
practice. `schema_auth.sql` adds `email`, `password_hash`, and refresh tokens;
`schema_dashboard.sql` adds resume metadata and dashboard history. Both auth and
dashboard schemas are also applied idempotently by the backend on first shared
database use. Auth endpoints:

- `POST /api/auth/signup`
- `POST /api/auth/login`
- `POST /api/auth/refresh`
- `POST /api/auth/logout`
- `GET /api/auth/me`

Protected routes send `Authorization: Bearer <access_token>`.

## Dashboard persistence

`schema_dashboard.sql`:

- `students.resume_object_key` — MinIO object for the saved resume
- `interviews` — mock-interview Q&A summary + facial analysis JSON
- `adaptive_sessions` — per-session mastered/learnt concept snapshots

Resume files are stored in MinIO; dashboard aggregates are queried from
Postgres. A practice-session snapshot and interview report are persisted when a
logged-in student completes the corresponding workflow. See the
[dashboard guide](app/features/dashboard/README.md).
