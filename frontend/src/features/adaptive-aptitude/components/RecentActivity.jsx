import { useEffect, useState } from "react";
import { dashboardApi } from "../../dashboard/api";
import "./RecentActivity.css";

function formatWhen(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function RecentActivity() {
  const [history, setHistory] = useState([]);
  const [status, setStatus] = useState("loading");

  useEffect(() => {
    let active = true;
    dashboardApi.overview()
      .then((data) => {
        if (!active) return;
        setHistory((data?.history || []).slice(0, 10));
        setStatus("ready");
      })
      .catch(() => {
        if (active) setStatus("error");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="practice-activity" aria-labelledby="practice-activity-title">
      <div className="review-header">
        <div>
          <p className="practice-activity-kicker">Answer log</p>
          <h2 id="practice-activity-title">Recent activity</h2>
        </div>
        <span className="faint">Latest 10</span>
      </div>

      {status === "loading" && <p className="muted">Loading recent answers...</p>}
      {status === "error" && <p className="warning-text">Recent answers could not be loaded.</p>}
      {status === "ready" && history.length === 0 && (
        <p className="muted">Answers from practice sessions will appear here.</p>
      )}
      {status === "ready" && history.length > 0 && (
        <div className="practice-activity-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>When</th>
                <th>Subject</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {history.map((item, index) => (
                <tr key={`${item.timestamp}-${index}`}>
                  <td className="faint">{formatWhen(item.timestamp)}</td>
                  <td>{item.subject || item.topic}</td>
                  <td className={item.correct ? "practice-result-correct" : "practice-result-incorrect"}>
                    {item.correct ? "Correct" : "Incorrect"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}