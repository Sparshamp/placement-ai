# Job recommendation

Upload a resume → hybrid match against the job CSV → skill-gap analysis → Ollama-tailored resume as Markdown + `.docx`.

## Pipeline

1. **Parse** PDF / DOCX / TXT (`resume_processing/`)
2. **Segment + NER + embeddings** (spaCy, skillNer, BGE)
3. **Match** Chroma retrieval → ColBERT MaxSim → MS-MARCO cross-encoder (`models/hybrid_pipeline_matcher.py`)
4. **Skill overlap** vs job skills
5. **Skill-gap roadmap** (`skill_gap_llm.py`, `skill_gap_analysis.py`). Ollama reads the resume and the top-5 job descriptions and returns a roadmap of at most 5 skills (plus strengths, encouragement, one next step). Python then drops anything the resume already shows or no job description asks for, works out which roles each skill unlocks, and orders prerequisites first. If Ollama is down or unusable, a rule-based roadmap with the identical shape is returned. Tunables: `SKILL_GAP_MODEL`, `SKILL_GAP_NUM_CTX` (default 8192), `SKILL_GAP_TIMEOUT` (default 120s).
6. **Tailor** send the original resume and selected job description to Ollama; Python validates source evidence and writes the Word file (`tailoring/resume_tailoring.py`)

Ollama cannot emit a valid `.docx` binary. The model returns JSON (`resume_markdown`, `ats_focus`, `tailoring_summary`); `python-docx` builds the download.

If Ollama is unavailable or returns unsupported resume content, tailoring falls back to a source-preserving reorder. That fallback only includes skills explicitly found in the resume. Successful Ollama tailoring is restricted to verbatim source content, so an unsupported paraphrase is rejected rather than shown. Skill-gap results always use one source: Ollama when its output validates, otherwise the rule-based roadmap. Only real coach answers are cached per session.

## API (`/api/job-recommendation`)

| Method | Path |
|---|---|
| POST | `/sessions` file field `resume` |
| GET | `/sessions/{id}` |
| GET | `/sessions/{id}/jobs/{jobIndex}` |
| GET | `/sessions/{id}/skill-gap-analysis` |
| POST | `/sessions/{id}/jobs/{jobIndex}/tailored-resume` |
| GET | `/sessions/{id}/jobs/{jobIndex}/tailored-resume.docx` |

Recommendation sessions are in-memory. Re-upload after an API restart.

## First-time jobs index

CSV: `data/jobs/all_jobs_v4.csv`

```powershell
cd backend
$env:JOB_INGEST_MAX = "200"
python -m app.features.job_recommendation.ingest_jobs
```

On macOS/Linux:

```bash
JOB_INGEST_MAX=200 python -m app.features.job_recommendation.ingest_jobs
```

Omit the variable to ingest the full CSV (slow). The index is persisted under
`data/jobs_db/` (gitignored).

Hugging Face models download on first use:

- `BAAI/bge-large-en-v1.5`
- `bert-base-uncased` (ColBERT)
- `cross-encoder/ms-marco-MiniLM-L-6-v2`

Also required: `python -m spacy download en_core_web_lg`.
