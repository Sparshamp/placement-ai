import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import SkillGapAnalysis from "./components/SkillGapAnalysis";

const analysis = (overrides = {}) => ({
  jobsAnalyzed: 2,
  roles: [
    { jobIndex: 1, label: "Backend Engineer", matchPercent: 60 },
    { jobIndex: 2, label: "Frontend Engineer", matchPercent: 40 },
  ],
  plan: {
    headline: "Add React to your JavaScript base",
    encouragement: "Your Python and JavaScript work is a solid base.",
    strengths: [{ skill: "Python", proof: "Python developer" }],
    roadmap: [
      { order: 1, skill: "CSS", why: "Needed for interface work", roles: ["Frontend Engineer"], buildsOn: "", weeks: 1, practice: "" },
      { order: 2, skill: "React", why: "Frontend role builds UIs with it", roles: ["Frontend Engineer"], buildsOn: "JavaScript", weeks: 3, practice: "Build a small todo app" },
    ],
    nextStep: "Build one small React page this week.",
    usedLlm: true,
    backend: "ollama",
    ...overrides,
  },
});

describe("SkillGapAnalysis roadmap", () => {
  it("shows headline, strengths, ordered steps and the next action", () => {
    render(<SkillGapAnalysis analysis={analysis()} onClose={vi.fn()} />);
    expect(screen.getByText("Add React to your JavaScript base")).toBeInTheDocument();
    expect(screen.getByText("Python")).toBeInTheDocument();
    const steps = screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent);
    expect(steps.slice(0, 2)).toEqual(["CSS", "React"]);
    expect(screen.getByText(/Build a small todo app/)).toBeInTheDocument();
    expect(screen.getByText("Build one small React page this week.")).toBeInTheDocument();
    expect(screen.queryByText(/AI coach is offline/)).not.toBeInTheDocument();
  });

  it("tracks progress when a step is marked done", () => {
    render(<SkillGapAnalysis analysis={analysis()} onClose={vi.fn()} />);
    expect(screen.getByText("0 of 2 done")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Mark CSS as done" }));
    expect(screen.getByText("1 of 2 done")).toBeInTheDocument();
  });

  it("flags the offline estimate when the coach was not used", () => {
    render(<SkillGapAnalysis analysis={analysis({ usedLlm: false, backend: "grounded-fallback" })} onClose={vi.fn()} />);
    expect(screen.getByText(/AI coach is offline/)).toBeInTheDocument();
  });

  it("shows a positive message instead of an empty roadmap", () => {
    render(<SkillGapAnalysis analysis={analysis({ roadmap: [] })} onClose={vi.fn()} />);
    expect(screen.getByText(/No clear skill gaps/)).toBeInTheDocument();
  });

  it("calls onClose", () => {
    const onClose = vi.fn();
    render(<SkillGapAnalysis analysis={analysis()} onClose={onClose} />);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalled();
  });
});
