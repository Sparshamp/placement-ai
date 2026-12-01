"""Student dashboard: resume in MinIO, interview history, adaptive rollups."""
from __future__ import annotations

import json
import logging
import mimetypes
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.shared import db
from app.shared import storage

logger = logging.getLogger(__name__)

ALLOWED_RESUME = {".pdf", ".docx", ".txt"}
MAX_RESUME_BYTES = 5 * 1024 * 1024
MASTERY_THRESHOLD = 0.80


def _iso(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _student_row(student_id: str) -> dict:
    engine = db.get_engine()
    with engine.connect() as conn:
        row = conn.exec_driver_sql(
            """
            SELECT student_id, email, display_name, created_at,
                   resume_object_key, resume_filename, resume_uploaded_at
            FROM students
            WHERE student_id = %s
            """,
            (student_id,),
        ).mappings().fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Student not found.")
    return dict(row)


def save_resume(student_id: str, upload: UploadFile) -> dict:
    filename = Path(upload.filename or "resume").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_RESUME:
        raise HTTPException(status_code=400, detail="Please upload a PDF, Word (.docx), or text resume.")

    data = upload.file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(data) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=400, detail="That file is too large. Please upload a resume under 5 MB.")

    current = _student_row(student_id)
    object_key = f"students/{student_id}/resume{suffix}"
    content_type = upload.content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
    try:
        if current.get("resume_object_key") and current["resume_object_key"] != object_key:
            storage.delete_resume(current["resume_object_key"])
        storage.put_resume(object_key, data, content_type, filename)
    except Exception as exc:
        logger.exception("MinIO resume upload failed")
        raise HTTPException(status_code=503, detail="Could not store the resume right now. Is MinIO running?") from exc

    engine = db.get_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            UPDATE students
            SET resume_object_key = %s, resume_filename = %s, resume_uploaded_at = now()
            WHERE student_id = %s
            """,
            (object_key, filename, student_id),
        )
    return get_overview(student_id)["resume"]


def download_resume(student_id: str) -> tuple[bytes, str, str]:
    row = _student_row(student_id)
    key = row.get("resume_object_key")
    if not key:
        raise HTTPException(status_code=404, detail="No resume uploaded yet.")
    try:
        body, content_type = storage.get_resume(key)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Could not read the stored resume.") from exc
    return body, content_type, row.get("resume_filename") or "resume"


def record_interview(student_id: str, domain: str, job_description: str, qa_summary: str, facial_analysis: dict) -> None:
    if not student_id:
        raise ValueError("Cannot store an interview without a student id.")
    engine = db.get_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            INSERT INTO interviews (student_id, domain, job_description, qa_summary, facial_analysis)
            VALUES (%s, %s, %s, %s, CAST(%s AS jsonb))
            """,
            (
                student_id,
                domain or "",
                (job_description or "")[:4000],
                qa_summary or "",
                json.dumps(facial_analysis or {}),
            ),
        )


def snapshot_adaptive_session(student_id: str, session_id: str, practice_category: str | None = None) -> None:
    engine = db.get_engine()
    with engine.connect() as conn:
        skills = conn.exec_driver_sql(
            """
            SELECT sm.concept_id, c.canonical_topic AS topic, c.subtopic, sm.skill_score, sm.attempts
            FROM student_mastery sm
            JOIN concepts c ON c.concept_id = sm.concept_id
            WHERE sm.student_id = %s AND sm.attempts > 0
            """,
            (student_id,),
        ).mappings().fetchall()
        session = conn.exec_driver_sql(
            """
            SELECT session_id, practice_category, questions_asked, correct_count, started_at
            FROM student_sessions WHERE session_id = %s
            """,
            (session_id,),
        ).mappings().fetchone()

    learnt = [
        {"concept_id": r["concept_id"], "topic": r["topic"], "subtopic": r["subtopic"], "score": round(float(r["skill_score"] or 0), 3)}
        for r in skills
    ]
    mastered = [c for c in learnt if c["score"] >= MASTERY_THRESHOLD]
    category = practice_category or (session["practice_category"] if session else None)
    asked = session["questions_asked"] if session else 0
    correct = session["correct_count"] if session else 0
    started = session["started_at"] if session else None

    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            INSERT INTO adaptive_sessions (
                adaptive_session_id, student_id, practice_category,
                mastered_concepts, learnt_concepts, questions_asked, correct_count,
                started_at, ended_at, updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now(), now())
            ON CONFLICT (adaptive_session_id) DO UPDATE SET
                practice_category = EXCLUDED.practice_category,
                mastered_concepts = EXCLUDED.mastered_concepts,
                learnt_concepts = EXCLUDED.learnt_concepts,
                questions_asked = EXCLUDED.questions_asked,
                correct_count = EXCLUDED.correct_count,
                ended_at = now(),
                updated_at = now()
            """,
            (
                session_id, student_id, category,
                json.dumps(mastered), json.dumps(learnt), asked, correct, started,
            ),
        )


def get_overview(student_id: str) -> dict:
    row = _student_row(student_id)
    engine = db.get_engine()

    with engine.connect() as conn:
        subjects = conn.exec_driver_sql(
            """
            SELECT c.canonical_subject AS subject,
                   COUNT(*) AS concepts_seen,
                   AVG(sm.skill_score) AS avg_mastery,
                   SUM(CASE WHEN sm.skill_score >= %s THEN 1 ELSE 0 END) AS mastered_count,
                   SUM(sm.attempts) AS total_attempts,
                   CASE WHEN SUM(sm.attempts) > 0
                        THEN SUM(sm.correct_count)::float / SUM(sm.attempts)
                        ELSE 0 END AS accuracy
            FROM student_mastery sm
            JOIN concepts c ON c.concept_id = sm.concept_id
            WHERE sm.student_id = %s AND sm.attempts > 0
            GROUP BY c.canonical_subject
            ORDER BY avg_mastery DESC
            """,
            (MASTERY_THRESHOLD, student_id),
        ).mappings().fetchall()

        history = conn.exec_driver_sql(
            """
            SELECT sr.answered_at AS timestamp, c.canonical_subject AS subject,
                   c.canonical_topic AS topic, sr.difficulty_at_ask AS difficulty,
                   sr.is_correct AS correct
            FROM student_responses sr
            LEFT JOIN concepts c ON c.concept_id = sr.concept_id
            WHERE sr.student_id = %s
            ORDER BY sr.answered_at DESC
            LIMIT 10
            """,
            (student_id,),
        ).mappings().fetchall()

        interview_total = 0
        try:
            interviews = conn.exec_driver_sql(
                """
                SELECT interview_id, domain, qa_summary, facial_analysis, created_at
                FROM interviews WHERE student_id = %s
                ORDER BY created_at DESC LIMIT 50
                """,
                (student_id,),
            ).mappings().fetchall()
            interview_total = conn.exec_driver_sql(
                "SELECT COUNT(*) FROM interviews WHERE student_id = %s",
                (student_id,),
            ).scalar() or 0
        except Exception:
            logger.exception("Could not load interview history for %s", student_id)
            interviews = []

        try:
            adaptive_rows = conn.exec_driver_sql(
                """
                SELECT adaptive_session_id, practice_category, mastered_concepts,
                       learnt_concepts, questions_asked, correct_count,
                       started_at, ended_at
                FROM adaptive_sessions WHERE student_id = %s
                ORDER BY updated_at DESC LIMIT 100
                """,
                (student_id,),
            ).mappings().fetchall()
        except Exception:
            adaptive_rows = []

        session_count = conn.exec_driver_sql(
            "SELECT COUNT(*) FROM student_sessions WHERE student_id = %s",
            (student_id,),
        ).scalar() or 0

    subject_list = [
        {
            "subject": s["subject"],
            "concepts_seen": int(s["concepts_seen"] or 0),
            "avg_mastery": round(float(s["avg_mastery"] or 0), 3),
            "mastered_count": int(s["mastered_count"] or 0),
            "total_attempts": int(s["total_attempts"] or 0),
            "accuracy": round(float(s["accuracy"] or 0), 3),
        }
        for s in subjects
    ]
    total_mastered = sum(s["mastered_count"] for s in subject_list)
    total_attempts = sum(s["total_attempts"] for s in subject_list)
    total_correct = sum(int(s["accuracy"] * s["total_attempts"]) for s in subject_list)
    overall_accuracy = round(total_correct / total_attempts, 3) if total_attempts else 0.0

    interview_list = []
    for item in interviews:
        facial = item.get("facial_analysis") or {}
        if isinstance(facial, str):
            try:
                facial = json.loads(facial)
            except json.JSONDecodeError:
                facial = {}
        interview_list.append({
            "interviewId": str(item["interview_id"]),
            "domain": item.get("domain") or "",
            "summary": item.get("qa_summary") or "",
            "overallEmotion": (facial or {}).get("overall_dominant") or "Neutral",
            "createdAt": _iso(item.get("created_at")),
        })

    adaptive_list = []
    for item in adaptive_rows:
        mastered = item.get("mastered_concepts") or []
        learnt = item.get("learnt_concepts") or []
        if isinstance(mastered, str):
            mastered = json.loads(mastered)
        if isinstance(learnt, str):
            learnt = json.loads(learnt)
        adaptive_list.append({
            "sessionId": str(item["adaptive_session_id"]),
            "practiceCategory": item.get("practice_category") or "",
            "masteredCount": len(mastered),
            "learntCount": len(learnt),
            "questionsAsked": item.get("questions_asked") or 0,
            "correctCount": item.get("correct_count") or 0,
            "startedAt": _iso(item.get("started_at")),
            "endedAt": _iso(item.get("ended_at")),
        })

    return {
        "student": {
            "studentId": row["student_id"],
            "email": row.get("email") or "",
            "displayName": row.get("display_name") or "",
            "createdAt": _iso(row.get("created_at")),
        },
        "resume": {
            "filename": row.get("resume_filename"),
            "uploadedAt": _iso(row.get("resume_uploaded_at")),
            "hasFile": bool(row.get("resume_object_key")),
        },
        "stats": {
            "subjectsTouched": len(subject_list),
            "conceptsMastered": total_mastered,
            "totalAttempts": total_attempts,
            "accuracy": overall_accuracy,
            "practiceSessions": int(session_count),
            "interviews": int(interview_total),
        },
        "subjects": subject_list,
        "history": [
            {
                "timestamp": _iso(h.get("timestamp")),
                "subject": h.get("subject") or "",
                "topic": h.get("topic") or "",
                "difficulty": h.get("difficulty") or "",
                "correct": bool(h.get("correct")),
            }
            for h in history
        ],
        "interviews": interview_list,
        "adaptiveSessions": adaptive_list,
    }
