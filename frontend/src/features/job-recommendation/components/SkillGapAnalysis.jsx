import { useState } from "react";

function weeksLabel(weeks) {
  return weeks <= 1 ? "~1 week" : `~${weeks} weeks`;
}

function Step({ step, done, onToggle, index }) {
  return (
    <li
      className={`roadmap-step${done ? " roadmap-step--done" : ""}`}
      style={{ "--i": index }}
    >
      <div className="roadmap-rail">
        <button
          type="button"
          className="roadmap-node"
          onClick={onToggle}
          aria-pressed={done}
          aria-label={`${done ? "Unmark" : "Mark"} ${step.skill} as done`}
        >
          {done ? "✓" : step.order}
        </button>
        <span className="roadmap-line" />
      </div>

      <div className="roadmap-card">
        <div className="roadmap-card-head">
          <h4>{step.skill}</h4>
          <span className="roadmap-weeks">{weeksLabel(step.weeks)}</span>
        </div>

        {step.buildsOn && (
          <p className="roadmap-builds">
            <span className="roadmap-have">{step.buildsOn}</span>
            <span aria-hidden="true">→</span>
            <span className="roadmap-target">{step.skill}</span>
          </p>
        )}

        {step.why && <p className="roadmap-why">{step.why}</p>}
        {step.practice && (
          <p className="roadmap-practice">
            <strong>Prove it:</strong> {step.practice}
          </p>
        )}

        {step.roles?.length > 0 && (
          <ul className="roadmap-roles" aria-label={`Roles that ask for ${step.skill}`}>
            {step.roles.map((role) => (
              <li key={role}>{role}</li>
            ))}
          </ul>
        )}
      </div>
    </li>
  );
}

export default function SkillGapAnalysis({ analysis, onClose }) {
  const [doneSteps, setDoneSteps] = useState(() => new Set());
  if (!analysis) return null;

  const { plan, roles = [], jobsAnalyzed = 0 } = analysis;
  const roadmap = plan?.roadmap || [];
  const strengths = plan?.strengths || [];
  const doneCount = roadmap.filter((s) => doneSteps.has(s.skill)).length;

  // The goal node lists the roles the roadmap actually unlocks.
  const unlocked = [...new Set(roadmap.flatMap((s) => s.roles || []))];
  const goalRoles = unlocked.length ? unlocked : roles.map((r) => r.label);

  const toggle = (skill) =>
    setDoneSteps((prev) => {
      const next = new Set(prev);
      if (next.has(skill)) next.delete(skill);
      else next.add(skill);
      return next;
    });

  return (
    <div className="card skill-gap">
      <div className="review-header">
        <div>
          <h2>Your skill roadmap</h2>
          <p className="muted">
            Built from your resume and your top {jobsAnalyzed || roles.length} recommended role
            {(jobsAnalyzed || roles.length) === 1 ? "" : "s"}.
          </p>
        </div>
        <button type="button" className="subtle" onClick={onClose}>Close</button>
      </div>

      {!plan?.usedLlm && (
        <p className="roadmap-offline">
          AI coach is offline, so this is a quick estimate from keyword matching.
        </p>
      )}

      <section className="roadmap-hero">
        <p className="roadmap-headline">{plan?.headline}</p>
        {plan?.encouragement && <p className="roadmap-encourage">{plan.encouragement}</p>}
      </section>

      {strengths.length > 0 && (
        <section className="roadmap-section">
          <h3>You already have</h3>
          <ul className="roadmap-strengths">
            {strengths.map((s) => (
              <li key={s.skill} title={s.proof || undefined}>
                <span className="roadmap-check" aria-hidden="true">✓</span>
                {s.skill}
              </li>
            ))}
          </ul>
        </section>
      )}

      {roadmap.length > 0 ? (
        <section className="roadmap-section">
          <div className="roadmap-title-row">
            <h3>Learn next</h3>
            <span className="roadmap-progress-text">
              {doneCount} of {roadmap.length} done
            </span>
          </div>
          <div
            className="roadmap-progress"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={roadmap.length}
            aria-valuenow={doneCount}
          >
            <span style={{ width: `${(doneCount / roadmap.length) * 100}%` }} />
          </div>

          <ol className="roadmap">
            {roadmap.map((step, i) => (
              <Step
                key={step.skill}
                step={step}
                index={i}
                done={doneSteps.has(step.skill)}
                onToggle={() => toggle(step.skill)}
              />
            ))}
            <li className="roadmap-step roadmap-goal" style={{ "--i": roadmap.length }}>
              <div className="roadmap-rail">
                <span className="roadmap-node roadmap-node--goal" aria-hidden="true">★</span>
              </div>
              <div className="roadmap-card roadmap-card--goal">
                <h4>Stronger match for</h4>
                <ul className="roadmap-roles">
                  {goalRoles.map((role) => (
                    <li key={role}>{role}</li>
                  ))}
                </ul>
              </div>
            </li>
          </ol>
        </section>
      ) : (
        <p className="roadmap-clear">
          No clear skill gaps stand out for these roles. Apply to your closest matches.
        </p>
      )}

      {plan?.nextStep && (
        <p className="roadmap-next">
          <span className="roadmap-next-label">This week</span>
          {plan.nextStep}
        </p>
      )}
    </div>
  );
}
