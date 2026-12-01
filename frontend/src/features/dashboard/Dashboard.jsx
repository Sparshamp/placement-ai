import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../shared/auth/AuthContext";
import { dashboardApi } from "./api";
import "./dashboard.css";

function initials(name, email) {
  const source = (name || email || "?").trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return source.slice(0, 2).toUpperCase();
}

function pct(value) {
  return `${Math.round((value || 0) * 100)}%`;
}

function formatWhen(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function Dashboard() {
  const { student } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  async function load(showLoading = true) {
    if (showLoading) setLoading(true);
    setError(null);
    try {
      setData(await dashboardApi.overview());
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Could not load the dashboard.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleResumeChange(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const resume = await dashboardApi.uploadResume(file);
      setData((prev) => (prev ? { ...prev, resume } : prev));
      await load(false);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Could not upload that resume.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDownload() {
    try {
      await dashboardApi.downloadResume(data?.resume?.filename || "resume");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not download the resume.");
    }
  }

  const stats = data?.stats || {};
  const subjects = data?.subjects || [];
  const history = data?.history || [];
  const interviews = data?.interviews || [];
  const sessions = data?.adaptiveSessions || [];
  const displayName = data?.student?.displayName || student?.display_name || "there";
  const firstName = displayName.trim().split(/\s+/)[0] || "there";

  return (
    <div className="page-wide dash">
      <header className="dash-heading">
        <div>
          <p className="dash-eyebrow">STUDENT OVERVIEW</p>
          <h1>Welcome back, {firstName}</h1>
          <p className="muted">A clear view of your practice and interview progress.</p>
        </div>
        <div className="dash-identity">
          <div className="dash-avatar" aria-hidden="true">
            {initials(displayName, data?.student?.email || student?.email)}
          </div>
          <span>{data?.student?.email || student?.email}</span>
        </div>
      </header>

      <section className="dash-resume" aria-labelledby="resume-title">
        <div className="dash-resume-copy">
          <p className="dash-eyebrow">YOUR PROFILE</p>
          <h2 id="resume-title">Resume</h2>
          {data?.resume?.hasFile ? (
            <div>
              <p className="dash-resume-name">{data.resume.filename}</p>
              <p className="faint">Last updated {formatWhen(data.resume.uploadedAt)}</p>
            </div>
          ) : (
            <p className="muted">No resume saved yet.</p>
          )}
        </div>
        <div className="dash-resume-actions">
          <label className="button-link dash-file">
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={handleResumeChange}
              disabled={busy}
            />
            {busy ? "Uploading..." : data?.resume?.hasFile ? "Replace resume" : "Upload resume"}
          </label>
          {data?.resume?.hasFile && (
            <button type="button" onClick={handleDownload}>Download</button>
          )}
        </div>
      </section>

      {loading && <p className="dash-status muted" role="status">Loading your dashboard...</p>}
      {error && (
        <div className="dash-error" role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => load()}>Try again</button>
        </div>
      )}

      <section className="dash-metrics" aria-label="Learning statistics">
        <div className="dash-metric">
          <span className="dash-metric-value">{stats.conceptsMastered ?? 0}</span>
          <span className="muted">Concepts mastered</span>
        </div>
        <div className="dash-metric">
          <span className="dash-metric-value">{pct(stats.accuracy)}</span>
          <span className="muted">Practice accuracy</span>
        </div>
        <div className="dash-metric">
          <span className="dash-metric-value">{stats.practiceSessions ?? 0}</span>
          <span className="muted">Practice sessions</span>
        </div>
        <div className="dash-metric">
          <span className="dash-metric-value">{stats.interviews ?? 0}</span>
          <span className="muted">Mock interviews</span>
        </div>
      </section>

      <section className="dash-grid dash-grid-primary">
        <article className="dash-section">
          <div className="dash-section-heading">
            <div>
              <p className="dash-eyebrow">PRACTICE</p>
              <h2>Mastery by subject</h2>
            </div>
            <Link to="/practice">Start practice</Link>
          </div>
          {subjects.length === 0 ? (
            <p className="muted dash-empty">No practice data yet. Complete a session to see your progress here.</p>
          ) : (
            <div className="dash-subject-list">
              {subjects.map((s) => (
                <div key={s.subject} className="mastery-row">
                <div className="mastery-row-top">
                  <span>{s.subject}</span>
                  <span className="mono faint">{pct(s.avg_mastery)} <span aria-hidden="true">/</span> {s.mastered_count} mastered</span>
                </div>
                <div
                  className="bar-track"
                  role="progressbar"
                  aria-label={`${s.subject} mastery`}
                  aria-valuemin="0"
                  aria-valuemax="100"
                  aria-valuenow={Math.round(Math.min(1, s.avg_mastery || 0) * 100)}
                >
                  <div className="bar-fill" style={{ width: `${Math.min(100, (s.avg_mastery || 0) * 100)}%` }} />
                </div>
              </div>
              ))}
            </div>
          )}
        </article>

        <article className="dash-section">
          <div className="dash-section-heading">
            <div>
              <p className="dash-eyebrow">RECENT WORK</p>
              <h2>Practice sessions</h2>
            </div>
          </div>
          {sessions.length === 0 ? (
            <p className="muted dash-empty">Finished sessions will appear here.</p>
          ) : (
            <ul className="dash-session-list">
              {sessions.map((s) => (
                <li key={s.sessionId}>
                  <div className="dash-list-topline">
                    <strong>{s.practiceCategory || "Practice"}</strong>
                    <span className="faint">{formatWhen(s.endedAt || s.startedAt)}</span>
                  </div>
                  <p className="faint">
                    {s.correctCount}/{s.questionsAsked} correct <span aria-hidden="true">·</span> {s.masteredCount} mastered <span aria-hidden="true">·</span> {s.learntCount} learnt
                  </p>
                </li>
              ))}
            </ul>
          )}
        </article>
      </section>

      <section className="dash-grid dash-grid-secondary">
        <article className="dash-section">
          <div className="dash-section-heading">
            <div>
              <p className="dash-eyebrow">INTERVIEW PRACTICE</p>
              <h2>Interview history</h2>
            </div>
            <Link to="/interview">Start interview</Link>
          </div>
          {interviews.length === 0 ? (
            <p className="muted dash-empty">Completed mock interviews and feedback will appear here.</p>
          ) : (
            <ul className="dash-interview-list">
              {interviews.map((item) => (
                <li key={item.interviewId}>
                  <div className="dash-list-topline">
                    <strong>{item.domain || "Mock interview"}</strong>
                    <span className="emotion-pill">{item.overallEmotion}</span>
                  </div>
                  <p className="faint">{formatWhen(item.createdAt)}</p>
                  {item.summary && <p className="dash-interview-summary">{item.summary}</p>}
                </li>
              ))}
            </ul>
          )}
        </article>

        <article className="dash-section dash-activity">
          <div className="dash-section-heading">
            <div>
              <p className="dash-eyebrow">ANSWER LOG</p>
              <h2>Recent activity</h2>
            </div>
            <span className="faint">Latest 20</span>
          </div>
          {history.length === 0 ? (
            <p className="muted dash-empty">Answers from practice sessions will appear here.</p>
          ) : (
            <div className="dash-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>When</th>
                    <th>Subject</th>
                    <th>Result</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((h, i) => (
                    <tr key={`${h.timestamp}-${i}`}>
                      <td className="faint">{formatWhen(h.timestamp)}</td>
                      <td>{h.subject || h.topic}</td>
                      <td className={h.correct ? "dash-result-correct" : "dash-result-incorrect"}>
                        {h.correct ? "Correct" : "Incorrect"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </article>
      </section>
    </div>
  );
}
