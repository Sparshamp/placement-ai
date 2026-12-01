// src/features/interview-simulation/components/FeedbackPanel.jsx
const VERDICT_LABEL = {
  strong: "Strong answer",
  good: "Good, with gaps",
  needs_work: "Needs work",
};

export function VerdictChip({ verdict }) {
  const label = VERDICT_LABEL[verdict];
  if (!label) return null;
  return <span className={`verdict-chip verdict-chip--${verdict}`}>{label}</span>;
}

export function FeedbackRows({ feedback }) {
  return (
    <>
      {feedback.wentWell && (
        <div className="feedback-row feedback-row--good">
          <span className="feedback-label">What worked</span>
          <p>{feedback.wentWell}</p>
        </div>
      )}
      {feedback.improve && (
        <div className="feedback-row feedback-row--improve">
          <span className="feedback-label">To improve</span>
          <p>{feedback.improve}</p>
        </div>
      )}
    </>
  );
}

export default function FeedbackPanel({ feedback, emotion }) {
  if (!feedback && !emotion) return null;
  return (
    <div className="feedback-panel">
      {feedback && (
        <>
          <div className="feedback-head">
            <h3>Feedback on your last answer</h3>
            <VerdictChip verdict={feedback.verdict} />
          </div>
          <FeedbackRows feedback={feedback} />
        </>
      )}
      {emotion && <p className="emotion-note">You appeared most: {emotion.dominant}</p>}
    </div>
  );
}
