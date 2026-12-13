import type {
  ClarificationAnswer,
  HealthResponse,
  ResearchCreateRequest,
  ResearchDetailResponse,
  ResearchStatusResponse,
  ResearchSummaryResponse,
  StructuredJobPosting,
} from "../types/research";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  const response = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore non-json body
    }
    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export const api = {
  getHealth: () => requestJson<HealthResponse>("/api/health"),

  listResearch: () => requestJson<ResearchSummaryResponse[]>("/api/research"),

  createResearch: (payload: ResearchCreateRequest) =>
    requestJson<ResearchStatusResponse>("/api/research", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  submitClarifications: (
    researchId: string,
    answers: ClarificationAnswer[],
    proceedWithDefaults = false
  ) =>
    requestJson<ResearchStatusResponse>(`/api/research/${researchId}/clarify`, {
      method: "POST",
      body: JSON.stringify({ answers, proceed_with_defaults: proceedWithDefaults }),
    }),

  getResearchStatus: (researchId: string) =>
    requestJson<ResearchStatusResponse>(`/api/research/${researchId}/status`),

  getResearchDetail: (researchId: string) =>
    requestJson<ResearchDetailResponse>(`/api/research/${researchId}`),

  getPostings: (
    researchId: string,
    params: {
      search?: string;
      source_platform?: string;
      experience_band?: string;
      skill?: string;
      remote_only?: boolean;
      sort_by?: string;
      sort_dir?: string;
    } = {}
  ) => {
    const sp = new URLSearchParams();
    if (params.search) sp.set("search", params.search);
    if (params.source_platform) sp.set("source_platform", params.source_platform);
    if (params.experience_band) sp.set("experience_band", params.experience_band);
    if (params.skill) sp.set("skill", params.skill);
    if (params.remote_only) sp.set("remote_only", "true");
    if (params.sort_by) sp.set("sort_by", params.sort_by);
    if (params.sort_dir) sp.set("sort_dir", params.sort_dir);
    const qs = sp.toString();
    return requestJson<{ research_id: string; total: number; items: StructuredJobPosting[] }>(
      `/api/research/${researchId}/postings${qs ? `?${qs}` : ""}`
    );
  },

  deleteResearch: (researchId: string) =>
    requestJson<void>(`/api/research/${researchId}`, { method: "DELETE" }),

  getCsvExportUrl: (researchId: string) => `${API_BASE}/api/research/${researchId}/export/csv`,

  getPdfExportUrl: (researchId: string) => `${API_BASE}/api/research/${researchId}/export/pdf`,
};
