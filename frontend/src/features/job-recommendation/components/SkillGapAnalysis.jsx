function percent(ratio) {
  return `${Math.round((ratio || 0) * 100)}%`;
}

function CoachingView({ analysis, onClose }) {
  const { explanation, jobBreakdown } = analysis;
  const whyBySkill = Object.fromEntries(
    (explanation.sequenceNotes || []).map((note) => [note.skill, note.why]),
  );

  return (
    <div className="card skill-gap">
      <div className="review-header">
        <div>
          <h2>Skill gap analysis</h2>
          <p className="muted">
            Coach notes for your top {jobBreakdown?.length || 0} recommended role
            {jobBreakdown?.length === 1 ? "" : "s"}, written from your resume and those job descriptions.
          </p>
        </div>
        <button type="button" className="subtle" onClick={onClose}>Close</button>
      </div>

      {explanation.headline && <p className="skill-gap-headline">{explanation.headline}</p>}
      {explanation.summary && <p className="skill-gap-summary">{explanation.summary}</p>}

      {explanation.jobAdvice?.length > 0 && (
        <div className="skill-gap-advice">
          {explanation.jobAdvice.map((item) => (
            <article key={item.title} className="skill-gap-advice-card">
              <h4>{item.title}</h4>
              {item.have?.length > 0 && (
                <p className="skill-gap-evidence">Already on your resume: {item.have.join(", ")}</p>
              )}
              {item.learn?.length > 0 && (
                <p className="skill-gap-evidence">This description asks you to add: {item.learn.join(", ")}</p>
              )}
              <p>{item.advice}</p>
            </article>
          ))}
        </div>
      )}

      {explanation.strategicLearningSequence?.length > 0 && (
        <>
          <h3>What to learn first</h3>
          <ol className="skill-gap-path">
            {explanation.strategicLearningSequence.map((skill) => (
              <li key={skill}>
                <strong>{skill}</strong>
                {whyBySkill[skill] && <p className="muted">{whyBySkill[skill]}</p>}
              </li>
            ))}
          </ol>
        </>
      )}

      {explanation.closing && <p className="skill-gap-closing">{explanation.closing}</p>}
      <p className="faint skill-gap-source">Written by the coach from your resume and these job descriptions.</p>
    </div>
  );
}

function RuleView({ analysis, onClose }) {
  const { focusTrack, learningPath, repeatedGaps, closestRoles, jobBreakdown, explanation } = analysis;
  const steps = (learningPath || []).slice(0, 6);
  const sharedGaps = (repeatedGaps || []).filter((gap) => gap.blocksRoles > 1).slice(0, 5);

  return (
    <div className="card skill-gap">
      <div className="review-header">
        <div>
          <h2>Skill gap analysis</h2>
          <p className="muted">
            Based on your top {jobBreakdown?.length || 0} recommended role
            {jobBreakdown?.length === 1 ? "" : "s"}
          </p>
        </div>
        <button type="button" className="subtle" onClick={onClose}>Close</button>
      </div>

      <p className="skill-gap-fallback-note">
        The coach is unavailable, so this view is the local skill comparison.
      </p>
      {explanation?.summary && <p className="skill-gap-summary">{explanation.summary}</p>}

      {focusTrack && (
        <p className="skill-gap-focus">
          <span className="skill-chip">{focusTrack.category}</span>
          <span>{focusTrack.reason}</span>
        </p>
      )}

      {steps.length > 0 && (
        <>
          <h3>Suggested learning path</h3>
          <ol className="skill-gap-path">
            {steps.map((step) => (
              <li key={step.skill}>
                <div className="skill-gap-path-title">
                  <strong>{step.skill}</strong>
                  {step.category && <span className="faint"> · {step.category}</span>}
                  {step.readiness && (
                    <span className={`readiness readiness--${step.readiness}`}>
                      {step.readiness.replaceAll("_", " ")}
                    </span>
                  )}
                </div>
                {step.note && <p className="muted">{step.note}</p>}
              </li>
            ))}
          </ol>
        </>
      )}

      {sharedGaps.length > 0 && (
        <>
          <h3>Skills blocking multiple roles</h3>
          <ul className="skill-gap-chips">
            {sharedGaps.map((gap) => (
              <li key={gap.skill}>
                <strong>{gap.skill}</strong>
                <span className="faint">
                  {" "}blocks {gap.blocksRoles} role{gap.blocksRoles === 1 ? "" : "s"}
                  {gap.roles?.length > 0 ? ` · ${gap.roles.join(", ")}` : ""}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}

      {closestRoles?.length > 0 && (
        <>
          <h3>Closest-matching roles</h3>
          <ul className="skill-gap-list">
            {closestRoles.map((role) => (
              <li key={role.jobIndex}>
                <strong>{role.title}</strong>
                {role.company ? ` at ${role.company}` : ""}
                <span className="faint"> — {percent(role.matchRatio)} skill match</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export default function SkillGapAnalysis({ analysis, onClose }) {
  if (!analysis) return null;
  if (analysis.explanation?.usedLlm) {
    return <CoachingView analysis={analysis} onClose={onClose} />;
  }
  return <RuleView analysis={analysis} onClose={onClose} />;
}
