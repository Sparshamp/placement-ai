# Adaptive aptitude

Picks the next practice question from a concept DAG using Bayesian Knowledge Tracing blended with an exponential moving average of recent correctness.

The live API uses the focused BKT/EMA selector with ε = 0.20 exploration. It
keeps practice on a concept until mastery or exhaustion before moving to an
unlocked concept. The research comparison scripts and their imported
`experiments` package are described in the root
[experiment runbook](../../../../README.md#adaptive-aptitude-experiments-and-reports); the package is not present in this checkout.

## How a session works

1. Student picks one of five `practice_category` buckets (not a single subject).
2. `POST /api/adaptive-aptitude/session/start` creates a `student_sessions` row and returns a UUID `session_id`.
3. Each `POST /question/answer` must send that `session_id`. Correctness is graded **server-side** from `question_id`.
4. Mastery is stored in `student_mastery` (`0.6 * BKT + 0.4 * EMA`). Score ≥ 0.80 counts as mastered.
5. After each answer the dashboard writes a snapshot into `adaptive_sessions` (mastered / learnt concepts).

Sessions are **category-scoped** so cross-subject prerequisites (for example Databases depending on Discrete Math) stay reachable.

## Code

```
adaptive_aptitude/
├── router.py
├── core/
│   ├── knowledge_model.py       # BKT/EMA math, per-subject params
│   ├── knowledge_model_pg.py    # Postgres student model
│   ├── concept_dag.py
│   └── question_selector.py
├── data/db_loader.py
├── data_resolved.py             # questions_resolved view + DAG
└── db/
    ├── schema.sql               # questions (Compose init)
    ├── schema_extended.sql      # students, sessions, mastery, concepts
    ├── schema_auth.sql
    └── schema_dashboard.sql
```

## HTTP (`/api/adaptive-aptitude`)

| Method | Path | Role |
|---|---|---|
| POST | `/session/start` | Start category-scoped session |
| GET | `/question/next` | Next question |
| POST | `/question/answer` | Grade + update mastery + next item |
| GET | `/student/{id}/summary` | Subject rollup |
| GET | `/student/{id}/skills` | Per-concept scores |
| GET | `/student/{id}/history` | Recent answers |
| GET | `/practice-categories` | Five buckets |
| GET | `/subjects` | Canonical subjects |
| GET | `/dag/{subject}` | Graph for visualization |

If Postgres is down at import time, the router logs a warning and serves an empty bank so the rest of the API can still start.

## Data setup

Use the [root from-scratch runbook](../../../../README.md) for database
creation, environment setup, taxonomy generation, image ingestion, and the
order in which to run them. In brief: apply the SQL schemas, run
`python scripts/run_full_pipeline.py --skip-schema`, then run
`python scripts/ingest_questions.py` to upload image assets.

JSON sources:

- `data/questions_clean.json`
- `data/questions_with_image.json`
- `data/images/` (MinIO objects `questions/<filename>`)
