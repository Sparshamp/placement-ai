// src/features/interview-simulation/components/SetupForm.jsx
import { useState } from "react";

export default function SetupForm({ onSubmit, loading }) {
  const [resumeFile, setResumeFile] = useState(null);
  const [jobDescription, setJobDescription] = useState("");
  const [jdFile, setJdFile] = useState(null);
  const [domain, setDomain] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!resumeFile) return; // only the resume is mandatory
    onSubmit(resumeFile, jobDescription, domain, jdFile);
  };

  return (
    <form className="setup-form" onSubmit={handleSubmit}>
      <h1>Mock Interview</h1>
      <p className="subhead">Upload your resume to begin. Role and job description are optional.</p>

      <div className="field">
        <label>Resume (PDF, DOC, DOCX, or TXT) *</label>
        <input
          type="file"
          accept=".pdf,.doc,.docx,.txt"
          required
          onChange={(e) => setResumeFile(e.target.files?.[0] ?? null)}
        />
      </div>

      <div className="field">
        <label>Role title (optional)</label>
        <input
          type="text"
          value={domain}
          onChange={(e) => setDomain(e.target.value)}
        />
      </div>

      <div className="field">
        <label>Job description (optional)</label>
        <textarea
          value={jobDescription}
          placeholder="Paste the job description, or upload a file below"
          onChange={(e) => setJobDescription(e.target.value)}
        />
        <input
          type="file"
          accept=".pdf,.doc,.docx,.txt"
          onChange={(e) => setJdFile(e.target.files?.[0] ?? null)}
        />
        {/* <small>Leave both empty to get questions based on your resume only.</small> */}
      </div>

      <button className="btn-primary" type="submit" disabled={loading}>
        {loading ? "Starting..." : "Start Interview"}
      </button>
    </form>
  );
}