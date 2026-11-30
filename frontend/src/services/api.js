const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";
const TOKEN_KEY = "gethired_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  constructor(message, status, details) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details || {};
  }
}

async function request(path, { method = "GET", body, isForm = false, signal } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (!isForm && body !== undefined) headers["Content-Type"] = "application/json";

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: isForm ? body : body !== undefined ? JSON.stringify(body) : undefined,
    signal,
  });

  if (response.status === 401 && token) {
    setToken(null);
    if (!window.location.pathname.startsWith("/login")) window.location.href = "/login";
  }

  if (response.status === 204) return null;

  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    if (!response.ok) throw new ApiError("Request failed", response.status);
    return response;
  }

  const data = await response.json();
  if (!response.ok) {
    const error = data.error || {};
    throw new ApiError(error.message || "Request failed", response.status, error.details || {});
  }
  return data;
}

export const api = {
  // auth
  register: (payload) => request("/auth/register", { method: "POST", body: payload }),
  login: (payload) => request("/auth/login", { method: "POST", body: payload }),
  me: () => request("/auth/me"),

  // providers & settings
  catalog: () => request("/providers/catalog"),
  listProviders: () => request("/providers"),
  createProvider: (payload) => request("/providers", { method: "POST", body: payload }),
  updateProvider: (id, payload) => request(`/providers/${id}`, { method: "PUT", body: payload }),
  deleteProvider: (id) => request(`/providers/${id}`, { method: "DELETE" }),
  replaceKey: (id, apiKey) => request(`/providers/${id}/api-key`, { method: "PUT", body: { api_key: apiKey } }),
  testProvider: (id) => request(`/providers/${id}/test`, { method: "POST" }),
  providerModels: (id, refresh = false) => request(`/providers/${id}/models?refresh=${refresh}`),
  allModels: () => request("/models"),
  refreshModels: () => request("/models/refresh", { method: "POST" }),
  getSettings: () => request("/settings/ai"),
  updateSettings: (payload) => request("/settings/ai", { method: "PUT", body: payload }),
  setRoute: (task, payload) => request(`/settings/ai/tasks/${task}`, { method: "PUT", body: payload }),
  getFreeModels: () => request("/free-models"),
  applyFreeModels: () => request("/free-models/apply", { method: "POST" }),

  // profile
  getProfile: () => request("/profile"),
  createProfile: (payload) => request("/profile", { method: "POST", body: payload }),
  updateProfile: (payload) => request("/profile", { method: "PUT", body: payload }),
  profileVersions: () => request("/profile/versions"),

  // documents
  uploadResume: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/upload/resume", { method: "POST", body: form, isForm: true });
  },
  uploadJobDescription: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/upload/job-description", { method: "POST", body: form, isForm: true });
  },
  importExtraction: (payload) => request("/profile/import", { method: "POST", body: payload }),
  uploadStatus: (id) => request(`/upload/${id}/status`),
  listDocuments: () => request("/documents"),
  deleteDocument: (id) => request(`/documents/${id}`, { method: "DELETE" }),

  // generation
  generateResume: (payload) => request("/resumes/generate", { method: "POST", body: payload }),
  resumeTemplates: () => request("/resumes/templates"),
  tailorPlan: (payload) => request("/resumes/tailor/plan", { method: "POST", body: payload }),
  approveTailor: (id, payload) => request(`/resumes/tailor/${id}/approve`, { method: "POST", body: payload }),
  rejectTailor: (id) => request(`/resumes/tailor/${id}/reject`, { method: "POST" }),
  setResumeTemplate: (template) => request("/settings/resume-template", { method: "PUT", body: { template } }),
  listResumes: () => request("/resumes"),
  deleteResume: (id) => request(`/resumes/${id}`, { method: "DELETE" }),
  generateCoverLetter: (payload) => request("/cover-letters/generate", { method: "POST", body: payload }),
  listCoverLetters: () => request("/cover-letters"),
  deleteCoverLetter: (id) => request(`/cover-letters/${id}`, { method: "DELETE" }),
  generatePortfolio: (payload) => request("/portfolios/generate", { method: "POST", body: payload }),
  previewPortfolio: async (id) => {
    const token = getToken();
    const response = await fetch(`${API_BASE}/portfolios/${id}/preview`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!response.ok) throw new ApiError("Preview unavailable", response.status);
    return response.text();
  },
  listPortfolios: () => request("/portfolios"),
  deletePortfolio: (id) => request(`/portfolios/${id}`, { method: "DELETE" }),

  // jobs
  analyzeJob: (payload) => request("/jobs/analyze", { method: "POST", body: payload }),
  matchJob: (payload) => request("/jobs/match", { method: "POST", body: payload }),
  gapPlan: (payload) => request("/jobs/gap-plan", { method: "POST", body: payload }),
  requirementTable: (payload) => request("/jobs/requirements", { method: "POST", body: payload }),
  applyGapPlan: (payload) => request("/jobs/gap-plan/apply", { method: "POST", body: payload }),
  listJobs: () => request("/jobs"),

  // ATS scoring
  scoreResume: (payload) => request("/ats/score", { method: "POST", body: payload }),
  compareResumes: (payload) => request("/ats/compare", { method: "POST", body: payload }),

  // Email templates
  emailTemplates: () => request("/emails/templates"),
  generateEmail: (payload) => request("/emails/generate", { method: "POST", body: payload }),
  exportEmail: async (payload, format = "pdf") => {
    const headers = { "Content-Type": "application/json" };
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    const response = await fetch(`${API_BASE}/emails/export?format=${format}`, {
      method: "POST", headers, body: JSON.stringify(payload),
    });
    if (!response.ok) {
      let message = "Email export failed";
      try { message = (await response.json()).error?.message || message; } catch { /* no JSON error */ }
      throw new ApiError(message, response.status);
    }
    return response.blob();
  },

  // health
  health: () => request("/health"),
  providerHealth: () => request("/health/providers"),
};

export async function downloadFile(path, filename) {
  const token = getToken();
  const response = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    throw new ApiError("Download failed", response.status);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export { API_BASE };
