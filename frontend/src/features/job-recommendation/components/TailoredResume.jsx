function ResumeDocument({ markdown }) {
  const blocks = [];
  let list = null;

  const flushList = () => {
    if (list) {
      blocks.push(<ul key={`list-${blocks.length}`}>{list}</ul>);
      list = null;
    }
  };

  String(markdown || "").split("\n").forEach((raw, index) => {
    const line = raw.trim();
    if (!line) {
      flushList();
      return;
    }
    if (line.startsWith("- ") || line.startsWith("* ")) {
      list = list || [];
      list.push(<li key={index}>{line.slice(2)}</li>);
      return;
    }
    flushList();
    if (line.startsWith("# ")) {
      blocks.push(<h3 key={index} className="resume-name">{line.slice(2)}</h3>);
    } else if (line.startsWith("## ")) {
      blocks.push(<h4 key={index} className="resume-section">{line.slice(3)}</h4>);
    } else if (line.startsWith("### ")) {
      blocks.push(<p key={index} className="resume-role">{line.slice(4)}</p>);
    } else {
      blocks.push(<p key={index}>{line}</p>);
    }
  });
  flushList();
  return <div className="resume-sheet">{blocks}</div>;
}

export default function TailoredResume({ result, downloadUrl, onClose }) {
  if (!result) return null;
  const coached = Boolean(result.usedLlm);

  return (
    <div className="card tailored-resume">
      <div className="review-header">
        <div>
          <h2>Tailored resume</h2>
          <p className="muted">
            {result.title}
            {result.company ? ` · ${result.company}` : ""}
          </p>
        </div>
        <button type="button" className="subtle" onClick={onClose}>Close</button>
      </div>

      <p className={coached ? "skill-gap-evidence" : "skill-gap-fallback-note"}>
        {coached
          ? "Rewritten from your original resume for this job description. Nothing was added that your resume does not already say."
          : "The coach is unavailable. This version only reorders lines already in your resume."}
      </p>
      {result.summary && <p>{result.summary}</p>}

      {result.focus?.length > 0 && (
        <p className="resume-focus">
          {result.focus.map((skill) => (
            <span key={skill} className="skill-chip">{skill}</span>
          ))}
        </p>
      )}

      <ResumeDocument markdown={result.resumeMarkdown} />

      <div className="job-card-actions">
        {downloadUrl && (
          <a href={downloadUrl} className="button-link primary-link">Download Word document</a>
        )}
        <button type="button" onClick={onClose}>Back to jobs</button>
      </div>
    </div>
  );
}
