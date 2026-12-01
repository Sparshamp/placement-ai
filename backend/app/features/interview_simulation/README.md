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

## How feedback works

Each answer makes **one** Ollama call (`llm.generate_turn`) that returns JSON with
`verdict` (strong / good / needs_work), `went_well`, `improve` (names mistakes and gives
the correct point), an optional `follow_up` question, and the `next_question`. The reply
carries `feedbackDetail` for the UI and `feedback` (the same text as one string, for speech).
If the model returns unusable JSON twice, the answer is marked `unrated` and the interview
carries on; a missing next question falls back to `generate_question`. Answers to follow-ups
are evaluated the same way. `GET /report` also returns `questionFeedback`, the feedback for
every answer including the last one. `OLLAMA_NUM_CTX` (config.py, default 4096) keeps the
resume, job description and transcript inside the model's context window.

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
