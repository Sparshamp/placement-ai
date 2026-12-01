import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import FeedbackPanel from "./FeedbackPanel";
import FinalReport from "./FinalReport";

const feedback = {
  verdict: "needs_work",
  wentWell: "You named the right data structure.",
  improve: "A hash map lookup is O(1) on average, not O(n).",
};

describe("FeedbackPanel", () => {
  it("shows what worked, what to improve and the verdict", () => {
    render(<FeedbackPanel feedback={feedback} emotion={null} />);
    expect(screen.getByText("Needs work")).toBeInTheDocument();
    expect(screen.getByText("What worked")).toBeInTheDocument();
    expect(screen.getByText("You named the right data structure.")).toBeInTheDocument();
    expect(screen.getByText("To improve")).toBeInTheDocument();
    expect(screen.getByText(/O\(1\) on average/)).toBeInTheDocument();
  });

  it("omits the verdict chip for unrated feedback and empty rows", () => {
    render(
      <FeedbackPanel
        feedback={{ verdict: "unrated", wentWell: "", improve: "Compare it with the key points." }}
        emotion={null}
      />,
    );
    expect(screen.queryByText("What worked")).not.toBeInTheDocument();
    expect(document.querySelector(".verdict-chip")).toBeNull();
    expect(screen.getByText("To improve")).toBeInTheDocument();
  });

  it("renders nothing without feedback or emotion", () => {
    const { container } = render(<FeedbackPanel feedback={null} emotion={null} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("FinalReport", () => {
  it("lists feedback for every answer, including the last one and follow-ups", () => {
    render(
      <FinalReport
        report={{
          finalReport: "Overall you did well.",
          emotionSummary: { overall_dominant: "Neutral" },
          questionFeedback: [
            { question: "How does a hash map work?", isFollowup: false, ...feedback },
            { question: "What about collisions?", isFollowup: true, verdict: "strong", wentWell: "Chaining explained well.", improve: "Add open addressing." },
          ],
        }}
      />,
    );
    expect(screen.getByText("Feedback on each answer")).toBeInTheDocument();
    expect(screen.getByText("How does a hash map work?")).toBeInTheDocument();
    expect(screen.getByText("Follow-up")).toBeInTheDocument();
    expect(screen.getByText("Chaining explained well.")).toBeInTheDocument();
  });
});
