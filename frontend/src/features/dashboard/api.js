import { httpClient } from "@shared/api/httpClient";

export const dashboardApi = {
  overview: () => httpClient.get("/api/dashboard").then((r) => r.data),

  uploadResume: (file) => {
    const form = new FormData();
    form.append("resume", file);
    return httpClient.post("/api/dashboard/resume", form).then((r) => r.data);
  },

  downloadResume: async (filename = "resume") => {
    const resp = await httpClient.get("/api/dashboard/resume", { responseType: "blob" });
    const url = URL.createObjectURL(resp.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },
};
