import type {
  OperationsControlTowerResponse,
  BottleneckHeatmapResponse,
  CaseDetail,
  CaseListResponse,
  DocumentItem,
  ExecutorPerformanceInsightsResponse,
  ExecutorPerformanceResponse,
  PortfolioAnalytics,
  PublicMastersPerformanceResponse,
  PublicTrackResponse,
  RiskDistributionResponse,
  StuckCasesResponse,
  StageEvent,
  TokenResponse,
  TrendsResponse,
} from "./types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException
    ? error.name === "AbortError"
    : error instanceof Error && error.name === "AbortError";
}

function getToken(): string | null {
  return localStorage.getItem("estateops_token");
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem("estateops_token", token);
  } else {
    localStorage.removeItem("estateops_token");
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers || {}),
    },
  });

  if (!response.ok) {
    throw new ApiError(response.status, `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export const api = {
  health: (init?: RequestInit) => request<{ status: string }>("/health", init),
  login: (username: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  listCases: (params: { q?: string; limit?: number; offset?: number }, init?: RequestInit) => {
    const search = new URLSearchParams();
    if (params.q) search.set("q", params.q);
    search.set("limit", String(params.limit ?? 20));
    search.set("offset", String(params.offset ?? 0));
    return request<CaseListResponse>(`/cases?${search.toString()}`, init);
  },
  getCase: (caseRef: string, init?: RequestInit) => request<CaseDetail>(`/cases/${encodeURIComponent(caseRef)}`, init),
  listStages: (caseRef: string, init?: RequestInit) =>
    request<StageEvent[]>(`/cases/${encodeURIComponent(caseRef)}/stages`, init),
  listDocuments: (caseRef: string, init?: RequestInit) =>
    request<DocumentItem[]>(`/cases/${encodeURIComponent(caseRef)}/documents`, init),
  portfolio: (init?: RequestInit) => request<PortfolioAnalytics>("/analytics/portfolio", init),
  trends: (init?: RequestInit) => request<TrendsResponse>("/analytics/trends", init),
  riskDistribution: (init?: RequestInit) => request<RiskDistributionResponse>("/analytics/risk-distribution", init),
  executorPerformance: (init?: RequestInit) => request<ExecutorPerformanceResponse>("/analytics/executor-performance", init),
  executorPerformanceInsights: (params: {
    province?: string;
    source_system?: string;
    risk_band?: "low" | "medium" | "high";
    q?: string;
  }, init?: RequestInit) => {
    const search = new URLSearchParams();
    if (params.province) search.set("province", params.province);
    if (params.source_system) search.set("source_system", params.source_system);
    if (params.risk_band) search.set("risk_band", params.risk_band);
    if (params.q) search.set("q", params.q);
    const suffix = search.toString();
    return request<ExecutorPerformanceInsightsResponse>(
      `/analytics/executor-performance-insights${suffix ? `?${suffix}` : ""}`,
      init
    );
  },
  bottleneckHeatmap: (init?: RequestInit) => request<BottleneckHeatmapResponse>("/analytics/bottleneck-heatmap", init),
  stuckCases: (init?: RequestInit) => request<StuckCasesResponse>("/analytics/stuck-cases", init),
  operationsControlTower: (init?: RequestInit) =>
    request<OperationsControlTowerResponse>("/analytics/operations-control-tower", init),
  publicTrack: (caseRef: string, pin?: string, init?: RequestInit) => {
    const search = new URLSearchParams();
    if (pin) search.set("pin", pin);
    const suffix = search.toString();
    return request<PublicTrackResponse>(`/public/track/${encodeURIComponent(caseRef)}${suffix ? `?${suffix}` : ""}`, init);
  },
  publicMastersPerformance: (init?: RequestInit) =>
    request<PublicMastersPerformanceResponse>("/public/masters-performance", init),
};
