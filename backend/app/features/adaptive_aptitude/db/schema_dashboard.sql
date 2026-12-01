-- Dashboard persistence: resume object key on students, interview
-- history, and a per-session adaptive summary. Safe to re-run.

ALTER TABLE students ADD COLUMN IF NOT EXISTS resume_object_key TEXT;
ALTER TABLE students ADD COLUMN IF NOT EXISTS resume_filename TEXT;
ALTER TABLE students ADD COLUMN IF NOT EXISTS resume_uploaded_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS interviews (
    interview_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id         TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    domain             TEXT,
    job_description    TEXT,
    qa_summary         TEXT,
    facial_analysis    JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_interviews_student ON interviews (student_id, created_at DESC);

CREATE TABLE IF NOT EXISTS adaptive_sessions (
    adaptive_session_id UUID PRIMARY KEY,
    student_id          TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    practice_category   TEXT,
    mastered_concepts   JSONB NOT NULL DEFAULT '[]'::jsonb,
    learnt_concepts     JSONB NOT NULL DEFAULT '[]'::jsonb,
    questions_asked     INTEGER NOT NULL DEFAULT 0,
    correct_count       INTEGER NOT NULL DEFAULT 0,
    started_at          TIMESTAMPTZ,
    ended_at            TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_adaptive_sessions_student
    ON adaptive_sessions (student_id, updated_at DESC);
