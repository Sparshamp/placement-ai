# app/features/interview_simulation/service.py
from .resume_reader import extract_resume_text
from fastapi import HTTPException
from .stt import transcribe_uploaded_audio
from .llm import generate_question, generate_turn, generate_final_report, compose_spoken_feedback
#from .tts import synthesize as tts_synthesize
from .config import NUM_QUESTIONS
from . import session_store, emotion_analyzer

async def _read_upload(upload, label: str) -> str:
    raw = await upload.read()
    try:
        return extract_resume_text(raw, upload.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"{label}: {exc}")
    except Exception:
        raise HTTPException(status_code=400, detail=f"{label}: could not read this file.")

async def start_session(resume_file, job_description: str = "", domain: str = "",
                        student_id: str | None = None, job_description_file=None):
    resume_text = await _read_upload(resume_file, "Resume")
    if not resume_text:
        raise HTTPException(status_code=400, detail="Resume: no readable text found in the file.")

    # The job description is optional: typed text, an uploaded file, both, or neither.
    jd_parts = [(job_description or "").strip()]
    if job_description_file is not None and job_description_file.filename:
        jd_parts.append(await _read_upload(job_description_file, "Job description"))
    job_description = "\n\n".join(p for p in jd_parts if p)
    domain = (domain or "").strip()

    session_id = session_store.create_session(resume_text, job_description, domain, student_id=student_id)
    session = session_store.get_session(session_id)

    intro = (
        f"Welcome to your mock interview for {domain}. " if domain
        else "Welcome to your mock interview. "
    ) + f"I will ask you {NUM_QUESTIONS} questions one by one. Let's begin."

    question = generate_question(1, [], context=session["context"])
    session["current_question"] = question

    return {
        "sessionId": session_id,
        "intro": intro,
        "question": question,
        "questionNum": 1,
        "totalQuestions": NUM_QUESTIONS,
    }

async def record_emotion_frame(session_id: str, frame_file):
    """Called repeatedly by the frontend while the user is answering."""
    session = session_store.get_session(session_id)
    raw = await frame_file.read()
    emotion = emotion_analyzer.analyze_frame(raw)
    session["current_question_emotions"].append(emotion)
    return {"ok": True}

def _aggregate_emotions(emotion_list: list[dict]) -> dict:
    if not emotion_list:
        return {"dominant": "Neutral", "scores": {}}

    dominants = [e["dominant"] for e in emotion_list]
    dominant = max(set(dominants), key=dominants.count)

    all_keys = {k for e in emotion_list for k in e["scores"].keys()}
    avg_scores = {
        k: round(sum(e["scores"].get(k, 0) for e in emotion_list) / len(emotion_list), 2)
        for k in all_keys
    }
    return {"dominant": dominant, "scores": avg_scores}

async def submit_answer(session_id: str, audio_file):
    session = session_store.get_session(session_id)
    raw = await audio_file.read()
    answer_text = transcribe_uploaded_audio(raw) or "[No answer detected]"

    # Real aggregation from frames collected during this answer
    emotion = _aggregate_emotions(session["current_question_emotions"])
    session["current_question_emotions"] = []   # reset for next question

    is_followup = session["awaiting_followup"]
    question = session["current_question"]
    q_num = session["q_num"]
    all_qa = session["all_qa"]

    # One model call: feedback on THIS answer + optional follow-up + next question.
    # For a follow-up answer, the original Q&A is passed as context, not as history.
    turn = generate_turn(
        question=question,
        answer=answer_text,
        previous_qa=all_qa[:-1] if is_followup else all_qa,
        parent_qa=all_qa[-1] if is_followup else None,
        context=session["context"],
        q_num=q_num,
        total=NUM_QUESTIONS,
        is_followup=is_followup,
    )
    detail = turn["feedback"]
    spoken = compose_spoken_feedback(detail)
    session["feedback_log"].append({"question": question, "isFollowup": is_followup, **detail})

    if is_followup:
        all_qa[-1]["answer"] += f" | Follow-up: {answer_text}"
        all_qa[-1]["feedback"] += f" {spoken}"
        session["awaiting_followup"] = False
    else:
        all_qa.append({"question": question, "answer": answer_text, "feedback": spoken})
        session["all_emotions"].append({"question_num": q_num, **emotion})

        # The model wants to probe this answer: ask the follow-up before moving on.
        if turn["follow_up"]:
            session["awaiting_followup"] = True
            session["current_question"] = turn["follow_up"]
            return {
                "feedback": spoken,
                "feedbackDetail": detail,
                "emotion": emotion,
                "nextQuestion": turn["follow_up"],
                "questionNum": q_num,
                "done": False,
                "isFollowup": True,
            }

    done = q_num >= NUM_QUESTIONS
    next_question = None
    if not done:
        session["q_num"] += 1
        next_question = turn["next_question"] or generate_question(
            session["q_num"], all_qa, context=session["context"]
        )
        session["current_question"] = next_question

    return {
        "feedback": spoken,
        "feedbackDetail": detail,
        "emotion": emotion,
        "nextQuestion": next_question,
        "questionNum": session["q_num"],
        "done": done,
        "isFollowup": False,
    }

async def get_final_report(session_id: str):
    session = session_store.get_session(session_id)
    final_report = generate_final_report(session["all_qa"], context=session["context"])

    dominants = [e["dominant"] for e in session["all_emotions"]]
    overall = max(set(dominants), key=dominants.count) if dominants else "Neutral"
    emotion_summary = {"overall_dominant": overall, "per_question": session["all_emotions"]}

    student_id = session.get("student_id")
    if student_id:
        try:
            from app.features.dashboard.service import record_interview
            ctx = session.get("context") or {}
            record_interview(
                student_id,
                ctx.get("domain") or "Resume-based",
                ctx.get("job_description") or "",
                final_report,
                emotion_summary,
            )
        except Exception:
            pass

    return {
        "finalReport": final_report,
        "emotionSummary": emotion_summary,
        "questionFeedback": session["feedback_log"],
    }

# Uncomment this to use edge TTS for TTS
'''async def synthesize_speech(text: str) -> bytes:
    return await tts_synthesize(text)
'''

async def close_session(session_id: str):
    session_store.delete_session(session_id)