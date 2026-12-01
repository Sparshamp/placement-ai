# Dashboard

Authenticated home page at `/`: profile, saved resume, practice mastery and
answer activity, and completed mock interviews (role and date). The root
[README](../../../../README.md) describes the full application startup.

## Data

| Store | Fields |
|---|---|
| `students` | `student_id`, `display_name`, email, `resume_object_key` (MinIO), `resume_filename` |
| `interviews` | `interview_id`, Q&A summary, facial-analysis JSON, FK `student_id` |
| `adaptive_sessions` | session id, mastered/learnt concepts JSON, FK `student_id` |

Schema: `../adaptive_aptitude/db/schema_dashboard.sql` (also applied
idempotently on first shared Postgres connection).

Resumes go to MinIO bucket `MINIO_RESUME_BUCKET` (default `student-resumes`), key `students/<id>/resume.<ext>`.

## API (`/api/dashboard`)

All routes require a Bearer token.

| Method | Path |
|---|---|
| GET | `/` | Overview JSON |
| POST | `/resume` | Replace stored resume |
| GET | `/resume` | Download stored file |

Practice answers call `snapshot_adaptive_session`. Interview reports call
`record_interview` when the interview session has a logged-in `student_id`.
Resume content is stored in MinIO; dashboard aggregates and metadata are read
from Postgres. Resume uploads accept PDF, DOCX, and TXT files up to 5 MB.
