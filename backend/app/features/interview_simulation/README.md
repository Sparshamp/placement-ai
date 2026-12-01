# Interview simulation

Mock interview: questions from the candidate resume + job description, spoken answers, facial emotion frames, and a final report.

## Runtime pieces

| Piece | Where |
|---|---|
| LLM questions / feedback / report | Ollama (`OLLAMA_BASE_URL` and `OLLAMA_MODEL` in `config.py`) |
| Speech-to-text | `backend/whisper_server.py` on port 8000 (`faster-whisper`, CPU int8) |
| Emotion | DeepFace on webcam JPEG frames |
| TTS | Browser `speechSynthesis` |

Runtime URLs and model settings are currently constants in `config.py`
(`WHISPER_SERVER_URL`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `NUM_QUESTIONS`);
they are not loaded from `backend/.env`. Update that file when the local
Whisper or Ollama services are hosted elsewhere.

## API (`/api/interview-simulation`)

| Method | Path |
|---|---|
| POST | `/sessions` (multipart: `resume`, `job_description`, `domain`) |
| POST | `/sessions/{id}/emotion-frame` |
| POST | `/sessions/{id}/answer` (audio blob) |
| GET | `/sessions/{id}/report` |
| DELETE | `/sessions/{id}` |

If the request is authenticated, the session stores `student_id`. The final report is inserted into `interviews` (`qa_summary` + `facial_analysis` JSON) for the dashboard.

Sessions are in-memory (`session_store.py`); restarting the API drops in-flight interviews. Completed reports that were persisted remain in Postgres.

## Local run extras

Start the API and infrastructure using the root
[runbook](../../../../README.md), then start these optional services when using
interviews:

```bash
# besides the main API
uvicorn whisper_server:app --port 8000
ollama serve
ollama pull llama3
```
