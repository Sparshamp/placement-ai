// src/features/interview-simulation/components/FinalReport.jsx
import { FeedbackRows, VerdictChip } from "./FeedbackPanel";

export default function FinalReport({ report }) {
  if (!report) return null;
  const items = report.questionFeedback || [];
  return (
    <div className="final-report">
      <h2>Final Report</h2>
      <div className="report-body">{report.finalReport}</div>

      {items.length > 0 && (
        <section className="review">
          <h3>Feedback on each answer</h3>
          <ol className="review-list">
            {items.map((item, i) => (
              <li key={i} className="review-item">
                <div className="review-top">
                  <p className="review-question">
                    {item.isFollowup && <span className="review-tag">Follow-up</span>}
                    {item.question}
                  </p>
                  <VerdictChip verdict={item.verdict} />
                </div>
                <FeedbackRows feedback={item} />
              </li>
            ))}
          </ol>
        </section>
      )}

      <p className="emotion-summary">
        Overall dominant emotion: {report.emotionSummary?.overall_dominant ?? "N/A"}
      </p>
    </div>
  );
}
