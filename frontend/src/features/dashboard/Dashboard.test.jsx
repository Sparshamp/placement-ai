import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import Dashboard from "./Dashboard";
import { dashboardApi } from "./api";

vi.mock("../../shared/auth/AuthContext", () => ({
  useAuth: () => ({ student: { display_name: "Asha Rao", email: "asha@example.com" } }),
}));

vi.mock("./api", () => ({
  dashboardApi: {
    overview: vi.fn(),
    uploadResume: vi.fn(),
    downloadResume: vi.fn(),
  },
}));

const overview = {
  student: { displayName: "Asha Rao", email: "asha@example.com" },
  resume: { hasFile: false, filename: null, uploadedAt: null },
  stats: { conceptsMastered: 4, accuracy: 0.83, practiceSessions: 2, interviews: 1 },
  subjects: [{ subject: "Databases", avg_mastery: 0.72, mastered_count: 3 }],
  adaptiveSessions: [
    {
      sessionId: "s1",
      practiceCategory: "Programming & DSA",
      correctCount: 4,
      questionsAsked: 10,
      masteredCount: 1,
      learntCount: 2,
      endedAt: "2026-11-30T11:00:00Z",
    },
  ],
  interviews: [
    {
      interviewId: "i1",
      domain: "Backend",
      createdAt: "2026-11-30T11:00:00Z",
    },
  ],
  history: [],
};

function renderDashboard() {
  return render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
}

describe("Dashboard", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("renders the overview metrics and subject mastery from the API", async () => {
    dashboardApi.overview.mockResolvedValue(overview);
    renderDashboard();

    expect(await screen.findByRole("heading", { name: "Welcome back, Asha" })).toBeInTheDocument();
    expect(screen.getByText("83%")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Databases mastery" })).toHaveAttribute("aria-valuenow", "72");
    expect(screen.getByRole("link", { name: "Start practice" })).toHaveAttribute("href", "/practice");
    expect(document.querySelector(".dash-scroll-subjects")).toBeTruthy();
    expect(document.querySelector(".dash-scroll-sessions")).toBeTruthy();
    expect(document.querySelector(".dash-scroll-interviews")).toBeTruthy();
    expect(screen.getByText("Programming & DSA")).toBeInTheDocument();
    expect(screen.getByText("Backend")).toBeInTheDocument();
    // Interview history shows only the role and date: no summary text, no emotion pill.
    expect(document.querySelector(".emotion-pill")).toBeNull();
    expect(document.querySelector(".dash-interview-summary")).toBeNull();
    expect(screen.queryByText("Recent activity")).not.toBeInTheDocument();
    expect(screen.queryByText("Latest 20")).not.toBeInTheDocument();
  });

  it("offers a retry when the overview request fails", async () => {
    dashboardApi.overview
      .mockRejectedValueOnce(new Error("Service offline"))
      .mockResolvedValueOnce(overview);
    renderDashboard();

    expect(await screen.findByRole("alert")).toHaveTextContent("Service offline");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Mastery by subject")).toBeInTheDocument();
  });
});