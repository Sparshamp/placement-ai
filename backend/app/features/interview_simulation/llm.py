# app/features/interview_simulation/llm.py

from __future__ import annotations

# ============================================================
#  llm.py  –  LLM via Ollama
#  Context (resume + JD) passed in at runtime from user input.
#  No hardcoded JD/skills/experience.
# ============================================================

import json
import requests
import re
from .config import OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_NUM_CTX, NUM_QUESTIONS


# ── Raw completion ────────────────────────────────────────────

def ollama_chat(system_prompt: str,
                user_message: str,
                temperature: float = 0.7,
                stream: bool = False,
                json_mode: bool = False,
                max_tokens: int | None = None) -> str:
    url     = f"{OLLAMA_BASE_URL}/api/chat"
    options = {"temperature": temperature, "num_ctx": OLLAMA_NUM_CTX}
    if max_tokens:
        options["num_predict"] = max_tokens
    payload = {
        "model":    OLLAMA_MODEL,
        "stream":   stream,
        "options":  options,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ],
    }
    if json_mode:
        payload["format"] = "json"

    try:
        resp = requests.post(url, json=payload, timeout=120)
        resp.raise_for_status()
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "[LLM] Cannot connect to Ollama. Make sure ollama serve is running."
        )

    if stream:
        full = []
        for line in resp.iter_lines():
            if line:
                data  = json.loads(line)
                token = data.get("message", {}).get("content", "")
                print(token, end="", flush=True)
                full.append(token)
                if data.get("done"):
                    break
        print()
        return "".join(full)

    return resp.json()["message"]["content"].strip()


# ── Build system prompt from runtime context ──────────────────

def _build_system_prompt(context: dict) -> str:
    domain          = (context.get("domain") or "").strip()
    resume_text     = context.get("resume") or "Not provided"
    job_description = (context.get("job_description") or "").strip()

    role_line = (
        f"You are a real interviewer at a company hiring for {domain} roles."
        if domain else
        "You are a real interviewer at a company conducting a general job interview."
    )
    if job_description:
        jd_block = (
            f"Here is the job description they are applying for:\n{job_description[:2000]}\n\n"
            "Use both documents to ask targeted, relevant questions and give feedback\n"
            "specific to this candidate's background and the role requirements."
        )
    else:
        jd_block = (
            "No job description or target role was provided. Base every question and all "
            "feedback on the resume only: the candidate's projects, skills, experience and "
            "education. Do not invent a company or a role."
        )

    return f"""{role_line}
You are having a live spoken conversation with a candidate sitting in front of you.

Your personality:
- Warm but professional. You genuinely want the candidate to do well.
- You speak like a human, not like a document. Short, direct sentences.
- You react naturally to what they say. A brief "got it" or "interesting" is fine.
- You never use bullet points, numbered lists, asterisks, or markdown of any kind.
- You never say things like "Certainly!" or "Great question!" or "That's a wonderful answer."
- You never lecture. You never explain what the candidate should have said.
- If the candidate missed something, probe it as a follow-up — don't tell them the answer.

Here is the candidate's resume:
{resume_text[:3000]}

{jd_block}
Keep every response under 3 sentences. Never summarise what the candidate just said back to them."""

def _build_coach_prompt(context: dict) -> str:
    domain          = (context.get("domain") or "").strip()
    resume_text     = context.get("resume") or "Not provided"
    job_description = (context.get("job_description") or "").strip()
    applying = f"applying for {domain} roles" if domain else "preparing for job interviews"
    jd_block = (
        f"Job description:\n{job_description[:1500]}"
        if job_description else
        "No job description was provided. Judge answers against the resume and general industry expectations."
    )
    return f"""You are an experienced interview coach running a PRACTICE interview for a student
{applying}. After every answer you give honest, specific feedback so the
student actually learns something, then the interview continues.

Your style:
- Direct and kind. Talk to the student as "you". Plain spoken English, no markdown, no lists.
- Be accurate. Never praise something that was wrong. Never invent things the student did not say.
- Never open with filler like "Great answer!", "Certainly!" or "Got it".
- The answer is a speech-to-text transcript. Ignore small transcription slips.

Student's resume:
{resume_text[:2500]}

{jd_block}"""

# ── Question style per slot ───────────────────────────────────

def _question_style(q_num: int, total: int) -> str:
    if q_num == 1:
        return (
            "This is the very first question. Start warm and casual — "
            "ask them to introduce themselves or walk through their background. "
            "Completely non-technical. One short sentence."
        )
    if q_num == 2:
        return (
            "Pick up on something specific from their introduction — "
            "a project, role, or tool they mentioned. Still light, just showing "
            "you were listening. One sentence."
        )
    if q_num == total:
        return (
            "Final question. Ask something open-ended and forward-looking — "
            "what excites them about this role, or where they want to grow. "
            "One sentence."
        )

    depth = "light-to-moderate" if q_num == 3 else "deep" if q_num >= total - 1 else "moderate"
    return (
        f"Ask a {depth} technical question relevant to the job description and resume. "
        "Either go deeper on something they've mentioned, or probe a gap between "
        "their background and the JD. One focused question only. No preamble."
    )


# ── Public API ────────────────────────────────────────────────

def generate_question(question_number: int,
                      previous_qa: list[dict] | None = None,
                      context: dict | None = None) -> str:
    context = context or {}
    system  = _build_system_prompt(context)

    history = ""
    if previous_qa:
        history = "\nConversation so far:\n"
        for i, qa in enumerate(previous_qa, 1):
            history += f"Q{i}: {qa['question']}\nA{i}: {qa['answer']}\n\n"

    style   = _question_style(question_number, NUM_QUESTIONS)
    user_msg = (
        f"{style}\n\n{history}"
        "Output only the question itself. Nothing before it, nothing after it."
    )
    return ollama_chat(system, user_msg, temperature=0.75)


# ── Feedback + next question (one call per answer) ───────────

NO_ANSWER = "[No answer detected]"
VERDICTS = {"strong", "good", "needs_work"}

_STAGE_HINT = {
    "intro": "This was the opening question about the student's background. Judge clarity, "
             "structure and relevance to the role. Do not grade facts.",
    "closing": "This was the closing question about motivation and growth. Judge how specific, "
               "honest and role-relevant the answer was. Do not grade facts.",
    "technical": "This was a technical or experience question. Judge correctness first, then "
                 "completeness and depth. If the student said something factually wrong, say so.",
}


def _stage(q_num: int, total: int) -> str:
    if q_num <= 2:
        return "intro"
    if q_num >= total:
        return "closing"
    return "technical"


def _build_coach_prompt(context: dict) -> str:
    domain          = context.get("domain", "Software Engineering")
    resume_text     = context.get("resume", "Not provided")
    job_description = context.get("job_description", "Not provided")
    return f"""You are an experienced interview coach running a PRACTICE interview for a student
applying for {domain} roles. After every answer you give honest, specific feedback so the
student actually learns something, then the interview continues.

Your style:
- Direct and kind. Talk to the student as "you". Plain spoken English, no markdown, no lists.
- Be accurate. Never praise something that was wrong. Never invent things the student did not say.
- Never open with filler like "Great answer!", "Certainly!" or "Got it".
- The answer is a speech-to-text transcript. Ignore small transcription slips.

Student's resume:
{resume_text[:2500]}

Job description:
{job_description[:1500]}"""


def _clean_line(value, max_words: int) -> str:
    text = re.sub(r"[*_`#>]+", "", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip().strip('"')
    words = text.split()
    if len(words) > max_words:
        text = " ".join(words[:max_words]).rstrip(",;:- ")
        if not text.endswith((".", "?", "!")):
            text += "."
    return text


def _is_blank_answer(answer: str) -> bool:
    cleaned = (answer or "").strip()
    return cleaned == NO_ANSWER or len(cleaned.split()) < 2


def compose_spoken_feedback(detail: dict) -> str:
    return " ".join(p for p in (detail.get("wentWell", ""), detail.get("improve", "")) if p).strip()


def _brief_history(previous_qa: list[dict] | None) -> str:
    if not previous_qa:
        return "None yet."
    return "\n".join(
        f"Q{i}: {qa['question']}\nA{i}: {str(qa['answer'])[:250]}"
        for i, qa in enumerate(previous_qa, 1)
    )


def _build_turn_message(question, answer, previous_qa, parent_qa, q_num, total, is_followup) -> str:
    stage = _STAGE_HINT[_stage(q_num, total)]
    if is_followup and parent_qa:
        asked = (
            f'Original question: "{parent_qa["question"]}"\n'
            f'Student\'s first answer: "{str(parent_qa["answer"]).split(" | Follow-up:")[0][:600]}"\n'
            f'Follow-up question you then asked: "{question}"'
        )
        what = "The student's answer to the FOLLOW-UP question"
    else:
        asked = f'Question asked: "{question}"'
        what = "The student's answer"

    last = q_num >= total
    if is_followup:
        follow_rule = '- "follow_up": must be "" because this answer was already a follow-up.'
    else:
        follow_rule = (
            '- "follow_up": ONE short spoken question that probes the weakest or vaguest part of '
            'the answer, ONLY if a pointed probe would help the student show more. Otherwise "".'
        )
    if last and is_followup:
        next_rule = '- "next_question": "" (the interview ends after this answer).'
    elif last:
        next_rule = ('- "next_question": "" (the interview ends after this answer, unless you set '
                     '"follow_up").')
    else:
        next_rule = (
            f'- "next_question": {_question_style(q_num + 1, total)} Do not repeat a topic already '
            'covered. Use "" if you set "follow_up" (you will ask the next question afterwards).'
        )

    return f"""Stage: {stage}

{asked}
{what}: "{answer[:1500]}"

Earlier in this interview:
{_brief_history(previous_qa)}

Return ONLY a JSON object with exactly these keys:
{{"verdict": "...", "went_well": "...", "improve": "...", "follow_up": "...", "next_question": "..."}}

Rules for each key:
- "verdict": "strong" if correct, relevant and reasonably complete; "good" if mostly right but
  missing something; "needs_work" if wrong, off-topic, vague or very thin.
- "went_well": one sentence, at most 20 words, naming something SPECIFIC the student actually said
  that was right or effective. If nothing was right, briefly acknowledge the attempt. Do not invent praise.
- "improve": at most 35 words. If the answer contains a mistake, name it and give the correct fact in
  one sentence. If something important is missing, name exactly what. If the answer was already
  strong, give one concrete way to make it sharper.
{follow_rule}
{next_rule}"""


def _parse_turn(raw: str, allow_follow_up: bool) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", (raw or "").strip()).strip()
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object in model output")
    data, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(data, dict):
        raise ValueError("model output is not an object")

    improve = _clean_line(data.get("improve"), 45)
    if not improve:
        raise ValueError("model gave no 'improve' feedback")
    verdict = str(data.get("verdict") or "").strip().lower().replace(" ", "_").replace("-", "_")
    if verdict not in VERDICTS:
        verdict = "good"

    follow_up = _clean_line(data.get("follow_up"), 40) if allow_follow_up else ""
    if follow_up and not follow_up.endswith("?"):
        follow_up = ""          # a follow-up has to be a question
    return {
        "feedback": {
            "verdict": verdict,
            "wentWell": _clean_line(data.get("went_well"), 28),
            "improve": improve,
        },
        "follow_up": follow_up,
        "next_question": _clean_line(data.get("next_question"), 45),
    }


def generate_turn(question: str,
                  answer: str,
                  previous_qa: list[dict] | None,
                  parent_qa: dict | None,
                  context: dict | None,
                  q_num: int,
                  total: int = NUM_QUESTIONS,
                  is_followup: bool = False) -> dict:
    """
    One model call that returns feedback on THIS answer, an optional follow-up
    question and the next question.

    Returns {"feedback": {verdict, wentWell, improve}, "follow_up": str, "next_question": str}.
    "next_question" may be empty; the caller falls back to generate_question().
    Raises RuntimeError only if Ollama itself is unreachable.
    """
    context = context or {}

    if _is_blank_answer(answer):
        return {
            "feedback": {
                "verdict": "needs_work",
                "wentWell": "",
                "improve": ("I couldn't pick up an answer to that one. Take a moment to think, "
                            "then speak clearly toward the mic, even a short answer helps."),
            },
            "follow_up": "",
            "next_question": "",
        }

    system = _build_coach_prompt(context)
    message = _build_turn_message(question, answer, previous_qa, parent_qa, q_num, total, is_followup)

    last_error = ""
    for attempt in range(2):
        user_msg = message if not attempt else (
            f"{message}\n\nYour previous reply was unusable ({last_error}). "
            "Return one valid JSON object only."
        )
        try:
            raw = ollama_chat(system, user_msg, temperature=0.3, json_mode=True, max_tokens=450)
            return _parse_turn(raw, allow_follow_up=not is_followup)
        except RuntimeError:
            raise                      # Ollama unreachable: let the API report it
        except Exception as exc:       # bad JSON / empty feedback: retry once
            last_error = str(exc)

    return {
        "feedback": {
            "verdict": "unrated",
            "wentWell": "",
            "improve": ("I couldn't generate detailed feedback for that answer. Compare it with "
                        "the key points of the question yourself and note what you would add."),
        },
        "follow_up": "",
        "next_question": "",
    }


def generate_final_report(all_qa: list[dict],
                          context: dict | None = None) -> str:
    """Overall performance report spoken aloud at the end."""
    context = context or {}
    system  = _build_system_prompt(context)

    summary_parts = []
    for i, item in enumerate(all_qa, 1):
        summary_parts.append(
            f"Q{i}: {item['question']}\n"
            f"Answer: {item['answer'][:300]}\n"
            f"Feedback: {item['feedback']}\n"
        )

    user_msg = f"""
Here is the complete interview transcript:

{"".join(summary_parts)}

Write a spoken performance summary the candidate will hear out loud.
Cover naturally in flowing paragraphs — no headers, no bullets, no numbers:
- Overall readiness for this role out of 10, with a one-line honest justification
- What they did well, with a specific example from their answers
- One or two genuine gaps relative to the job description
- Three concrete things to do before a real interview, specific to their gaps

Write directly to them. Warm, honest, specific. Under 200 words.
"""
    return ollama_chat(system, user_msg, temperature=0.5, stream=True)


# ── Connection check ──────────────────────────────────────────

def check_ollama_server():
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        if not any(OLLAMA_MODEL in m for m in models):
            raise RuntimeError(
                f"[LLM] Model '{OLLAMA_MODEL}' not found.\n"
                f"  Available: {models}\n"
                f"  Run: ollama pull {OLLAMA_MODEL}"
            )
        print(f"[LLM] Ollama OK — model '{OLLAMA_MODEL}' ready.")
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            f"[LLM] Cannot reach Ollama at {OLLAMA_BASE_URL}.\n"
            "  1. Check VPN / network\n"
            "  2. On GPU: set OLLAMA_HOST=0.0.0.0:11434 && ollama serve\n"
            "  3. Check GPU_SERVER_IP in config.py"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError(f"[LLM] Ollama at {OLLAMA_BASE_URL} timed out.")
