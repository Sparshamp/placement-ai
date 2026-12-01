# Placement AI

Unified placement-prep platform: adaptive aptitude practice, mock interviews,
job recommendations, AI resume tailoring, and a student dashboard.

PES University sixth-semester Capstone (UE23CS320B).

**Team:** Dhruthi Rajesh Kedilaya, Shreya C, Sparsha M P, Yogitha A S
**Guide:** Dr. Ashwini M Joshi

## Features (current)

| Feature | Frontend | Backend prefix |
|---|---|---|
| Auth (signup / login) | `/login`, `/signup` | `/api/auth` |
| Dashboard (profile, resume, stats) | `/` | `/api/dashboard` |
| Adaptive aptitude practice | `/practice` | `/api/adaptive-aptitude` |
| Mock interview | `/interview` | `/api/interview-simulation` |
| Job recommendations, skill-gap, tailored resume | `/jobs` | `/api/job-recommendation` |
| Whisper STT (interview answers) | — | `whisper_server.py` on port 8000 |

More detail lives next to each feature:

- [backend/README.md](backend/README.md) — API, Postgres, MinIO, pipelines, experiments
- [frontend/README.md](frontend/README.md) — Vite app, routes, env
- [Adaptive aptitude](backend/app/features/adaptive_aptitude/README.md)
- [Dashboard](backend/app/features/dashboard/README.md)
- [Interview simulation](backend/app/features/interview_simulation/README.md)
- [Job recommendation](backend/app/features/job_recommendation/README.md)

The root guide is the end-to-end setup and data runbook. Feature guides describe
only their module's API, storage, and runtime dependencies.

## Architecture

```
placement-ai/
├── backend/
│   ├── app/main.py                 # FastAPI app: includes every feature router
│   ├── app/shared/                 # auth, db, MinIO, security
│   ├── app/features/
│   │   ├── adaptive_aptitude/
│   │   ├── interview_simulation/
│   │   ├── job_recommendation/
│   │   └── dashboard/
│   ├── scripts/                    # ingest, mapping, experiments, reports
│   ├── docker-compose.yml          # Postgres + MinIO + Adminer
│   ├── whisper_server.py
│   └── requirements.txt
└── frontend/
    └── src/
        ├── App.jsx
        ├── shared/                 # layout, HTTP client, auth
        └── features/               # one folder per product area
```

## Tech stack

- **Frontend:** React 18, Vite 5, React Router 7, Axios
- **Backend:** FastAPI, Uvicorn, Python 3.11 or 3.12
- **Auth / dashboard:** PostgreSQL, JWT, MinIO (student resumes)
- **Adaptive aptitude:** PostgreSQL, BKT + EMA, concept DAG, MinIO question images
- **Interview:** Ollama, faster-whisper, DeepFace + OpenCV, browser Web Speech API
- **Jobs:** spaCy + skillNer, BGE embeddings, ChromaDB, ColBERT, cross-encoder, Ollama for tailoring and skill-gap copy

## Ports

| Service | Port | How it starts |
|---|---|---|
| Frontend | 5173 | `npm run dev` in `frontend/` |
| FastAPI (all features) | 8001 | `uvicorn app.main:app --port 8001` |
| Whisper STT | 8000 | `uvicorn whisper_server:app --port 8000` |
| Ollama | 11434 | `ollama serve` (local or remote GPU) |
| Postgres | 5434 (host) → 5432 (container) | `docker compose up` |
| MinIO API / console | 9000 / 9001 | `docker compose up` |
| Adminer | 8081 | `docker compose up` |

Host Postgres port comes from `POSTGRES_PORT` in `backend/.env` (example uses **5434**).

## Prerequisites

- Node.js 18+
- Python 3.11 or 3.12 and a virtualenv
- Docker Desktop (Postgres + MinIO)
- Optional: [Ollama](https://ollama.com) with a chat model (default `llama3`) for interviews, skill-gap, and resume tailoring

## Run from scratch

### 1. Clone and env files

```bash
cd placement-ai
cp backend/.env.example backend/.env
```

Create `frontend/.env` (Vite also works with the default below):

```env
VITE_API_BASE_URL=http://localhost:8001
```

Edit `backend/.env` if needed. The sample `QUESTIONS_*` paths are relative to
`backend/`, so run ingestion scripts from that directory. `QUESTION_IMAGES_DIR`
may be an empty/nonexistent directory if the question bank has no referenced
images, but referenced files must be present there for first-time upload.

- `QUESTIONS_CLEAN_JSON`
- `QUESTIONS_WITH_IMAGE_JSON`
- `QUESTION_IMAGES_DIR`

### 2. Python backend

```bash
cd backend
python -m venv venv
OR
py -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
# source venv/bin/activate

pip install -r requirements.txt
python -m spacy download en_core_web_lg
```

### 3. Frontend

```bash
cd frontend
npm ci
```

### 4. Create the database and storage

From `backend/` (so Compose reads `.env`):

```bash
cd backend
docker compose up -d
```

Wait until `adaptive_postgres` and `adaptive_minio` are healthy. On a new Docker
volume, Compose creates only the base `questions` table from `schema.sql`.
Apply the extended schema, followed by auth and dashboard schemas. Run these
commands from `backend/`.

```bash
# Windows PowerShell
Get-Content -Raw app\features\adaptive_aptitude\db\schema_extended.sql | docker exec -i adaptive_postgres psql -U adaptive_user -d adaptive_aptitude
Get-Content -Raw app\features\adaptive_aptitude\db\schema_auth.sql | docker exec -i adaptive_postgres psql -U adaptive_user -d adaptive_aptitude
Get-Content -Raw app\features\adaptive_aptitude\db\schema_dashboard.sql | docker exec -i adaptive_postgres psql -U adaptive_user -d adaptive_aptitude
```

macOS / Linux:

```bash
docker exec -i adaptive_postgres psql -U adaptive_user -d adaptive_aptitude < app/features/adaptive_aptitude/db/schema_extended.sql
docker exec -i adaptive_postgres psql -U adaptive_user -d adaptive_aptitude < app/features/adaptive_aptitude/db/schema_auth.sql
docker exec -i adaptive_postgres psql -U adaptive_user -d adaptive_aptitude < app/features/adaptive_aptitude/db/schema_dashboard.sql
```

The auth and dashboard SQL are also applied idempotently by the backend on its
first shared database connection. Applying them explicitly here makes a fresh
database's state easy to verify. If you already have a populated Docker volume,
apply schema changes manually; Compose init scripts do not rerun for existing
volumes.

### 5. Build the aptitude question bank and concept DAG

Still in `backend/`, with the virtual environment active. The scripts load
`backend/.env` themselves:

```bash
# Derive current taxonomy, concepts, and prerequisite edges from the JSON.
python scripts/run_full_pipeline.py --skip-schema

# Upload referenced question images to MinIO and attach their object keys.
python scripts/ingest_questions.py
```

`run_full_pipeline.py` syncs the JSON question set to Postgres, regenerates and
validates the mapping files under `backend/reports/`, and applies the canonical
maps, concepts, and heuristic prerequisite DAG. `ingest_questions.py` then
upserts the questions and uploads image references to MinIO. Keep this order:
the full-sync step can reset `image_key` from source JSON, while the ingest step
restores the MinIO object keys. Both scripts are safe to rerun.

The pipeline's schema step can also be run with `python
scripts/run_full_pipeline.py` when `psql` is installed and the host connection
values are available in the shell. Otherwise apply `schema_extended.sql` using
`docker exec` as above and use `--skip-schema`.

Together these commands upsert questions into Postgres, upload referenced
images to MinIO bucket `question-images`, rebuild canonical subject and
practice-category maps, and derive `concepts` plus the prerequisite DAG.

Optional maintenance scripts are listed in [backend/README.md](backend/README.md).

### 6. (Optional) Job index

The first `/jobs` upload builds a Chroma index from `all_jobs_v4.csv` (slow on CPU). To pre-build a smaller index:

```powershell
cd backend
# Windows PowerShell
$env:JOB_INGEST_MAX = "200"
python -m app.features.job_recommendation.ingest_jobs
```

On macOS/Linux, run `JOB_INGEST_MAX=200 python -m
app.features.job_recommendation.ingest_jobs` instead.

### 7. (Optional) Ollama (only for downloading ollama and it is listening on port 11434)

```bash
ollama serve
ollama pull llama3
```

The job-recommendation feature reads `OLLAMA_BASE_URL` and `OLLAMA_MODEL` from
`backend/.env`. Interview simulation currently uses the values in
`backend/app/features/interview_simulation/config.py`; change them there when
Ollama or Whisper is hosted somewhere other than localhost.

### 8. Start the app

Three terminals, venv activated for Python ones:

```bash
# Terminal 1 — interview STT only
cd backend
uvicorn whisper_server:app --port 8000

# Terminal 2 — API
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

# Terminal 3 — UI
cd frontend
npm run dev
```

Open [http://localhost:5173](http://localhost:5173), sign up, then:

- Dashboard `/` — resume upload (MinIO), practice/interview stats
- Practice `/practice` — adaptive questions
- Interview `/interview` — needs Whisper + Ollama
- Jobs `/jobs` — recommendations, skill-gap analysis, tailored `.docx`

## Adaptive aptitude experiments and reports

The research CLI scripts are `backend/scripts/run_experiments.py`,
`backend/scripts/sweep_bkt_params.py`, and `backend/scripts/generate_report.py`.
The current checkout does **not** contain the `backend/experiments/` package
imported by the experiment and sweep scripts, so those commands cannot run from
a clean checkout until that package is restored. The live application does not
depend on it; its production selector is implemented in
`app/features/adaptive_aptitude/core/question_selector.py`.

After restoring `backend/experiments/`, installing the report-only dependencies
(`matplotlib` and `tabulate`), and applying `schema_extended.sql`, run from
`backend/`:

```bash
cd backend
pip install matplotlib tabulate
python scripts/run_experiments.py --practice-category all --algorithm all --simulator both --n-students 200 --n-questions 100
python scripts/generate_report.py
```

The experiment command logs results in Postgres by default. Keep that enabled
when generating reports: `generate_report.py` reads completed runs from
`experiment_runs` and `experiment_metrics`. Reports are written under
`backend/reports/phase1/`. `--no-db` is only for a terminal-only experiment and
will not produce input for the report generator.

BKT parameter sweep (same `experiments` dependency):

```bash
python scripts/sweep_bkt_params.py --practice-category all --n-students 100 --n-questions 40
```

The live app does **not** need these scripts. Production selection is already in `app/features/adaptive_aptitude/core/question_selector.py`.

## What you do not need

- Ollama / Whisper — only for interview, skill-gap LLM copy, and AI resume tailoring. Practice and dashboard work without them.
- A GPU — Whisper can run CPU `int8`; DeepFace imports TensorFlow on CPU (slow first load).
- Rebuilding the jobs index on every start — Chroma persists under `backend/app/features/job_recommendation/data/jobs_db/`.
