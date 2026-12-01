import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import SkillGapAnalysis from "./components/SkillGapAnalysis";

describe("SkillGapAnalysis", () => {
  it("does not mix rule-based prerequisite notes into Ollama coaching", () => {
    render(
      <SkillGapAnalysis
        onClose={vi.fn()}
        analysis={{
          focusTrack: null,
          learningPath: [
            { skill: "React", category: "Frontend", readiness: "ready_now", note: "Rule fallback note" },
            { skill: "CSS", category: "Frontend", readiness: "start_fresh", note: "Another fallback note" },
          ],
          repeatedGaps: [],
          closestRoles: [],
          jobBreakdown: [{ title: "Frontend Engineer" }],
          explanation: {
            headline: "Build on JavaScript",
            summary: "React is the most relevant next step for the target role.",
            jobAdvice: [{ title: "Frontend Engineer", advice: "Build one focused React project." }],
            strategicLearningSequence: ["React"],
            closing: "Start with a small interface this week.",
            usedLlm: true,
            backend: "ollama",
          },
        }}
      />,
    );

    expect(screen.getByText("React", { selector: "strong" })).toBeInTheDocument();
    expect(screen.queryByText("CSS", { selector: "strong" })).not.toBeInTheDocument();
    expect(screen.queryByText("Rule fallback note")).not.toBeInTheDocument();
    expect(screen.queryByText("Another fallback note")).not.toBeInTheDocument();
    expect(screen.queryByText(/skills in Frontend/)).not.toBeInTheDocument();
    expect(screen.queryByText("Skills blocking multiple roles")).not.toBeInTheDocument();
  });

  it("shows only the local comparison when the coach is unavailable", () => {
    render(
      <SkillGapAnalysis
        onClose={vi.fn()}
        analysis={{
          focusTrack: {
            category: "Frontend",
            score: 2,
            reason: "2 of your top 2 recommended roles need skills in Frontend.",
          },
          learningPath: [
            { skill: "CSS", category: "Frontend", readiness: "start_fresh", note: "Rule fallback note" },
          ],
          repeatedGaps: [{ skill: "CSS", blocksRoles: 2, roles: ["Frontend Engineer"] }],
          closestRoles: [],
          jobBreakdown: [{ title: "Frontend Engineer" }],
          explanation: {
            headline: "Coach headline that must stay hidden",
            summary: "Local summary of the closest fit.",
            jobAdvice: [{ title: "Frontend Engineer", advice: "Coach advice that must stay hidden" }],
            strategicLearningSequence: ["CSS"],
            closing: "Coach closing that must stay hidden",
            usedLlm: false,
            backend: "grounded-fallback",
          },
        }}
      />,
    );

    expect(screen.getByText("Rule fallback note")).toBeInTheDocument();
    expect(screen.getByText(/skills in Frontend/)).toBeInTheDocument();
    expect(screen.queryByText("Coach headline that must stay hidden")).not.toBeInTheDocument();
    expect(screen.queryByText("Coach advice that must stay hidden")).not.toBeInTheDocument();
  });
});