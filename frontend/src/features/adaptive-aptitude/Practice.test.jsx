import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import Practice from "./Practice";
import { apiGet } from "./api";
import { dashboardApi } from "../dashboard/api";

vi.mock("../../shared/auth/AuthContext", () => ({
  useAuth: () => ({ student: { student_id: "student-1", display_name: "Asha Rao" } }),
}));

vi.mock("./api", () => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  ApiError: class ApiError extends Error {},
}));

vi.mock("../dashboard/api", () => ({
  dashboardApi: { overview: vi.fn() },
}));

describe("Practice landing page", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    apiGet.mockResolvedValue({ practice_categories: ["Aptitude"] });
    dashboardApi.overview.mockResolvedValue({
      history: [{ timestamp: "2026-12-01T10:00:00Z", subject: "General Aptitude", correct: true }],
    });
  });

  it("shows recent answer activity on the practice page", async () => {
    render(<Practice />);

    expect(await screen.findByRole("heading", { name: "Recent activity" })).toBeInTheDocument();
    expect(await screen.findByText("General Aptitude")).toBeInTheDocument();
    expect(screen.getByText("Correct")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Aptitude/ })).toBeInTheDocument();
  });
});