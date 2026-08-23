import type {
  BackendHealth,
  ManuscriptResponse,
  ReadingAnswer,
  ResearchRun,
  SeedPaper,
} from "@/lib/types";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 8000): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`/backend${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...init?.headers,
      },
      signal: controller.signal,
    });
    if (!response.ok) {
      let detail = `HTTP ${response.status}`;
      try {
        const payload = (await response.json()) as { detail?: string };
        detail = payload.detail ?? detail;
      } catch {
        // Preserve the HTTP status when an intermediary returns non-JSON content.
      }
      throw new ApiError(response.status, detail);
    }
    return (await response.json()) as T;
  } finally {
    window.clearTimeout(timer);
  }
}

export const api = {
  health: () => request<BackendHealth>("/health", undefined, 3500),

  createProject: (project: { project_id: string; title: string; idea: string }) =>
    request<{ project_id: string; status: string }>("/projects", {
      method: "POST",
      body: JSON.stringify(project),
    }),

  startRun: (payload: { project_id: string; idea: string; seed_papers: SeedPaper[] }) =>
    request<ResearchRun>("/runs", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        seed_papers: payload.seed_papers.map(
          ({ status: _status, evidenceGrade: _grade, topics: _topics, ...paper }) => paper,
        ),
      }),
    }, 45_000),

  askPaper: (paperId: string, question: string) =>
    request<ReadingAnswer>(`/papers/${encodeURIComponent(paperId)}/questions`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }, 30_000),

  getManuscript: (manuscriptId: string) =>
    request<ManuscriptResponse>(`/manuscripts/${encodeURIComponent(manuscriptId)}`),

  reviseManuscript: (manuscriptId: string, instructions: string, mode: "revise" | "polish") =>
    request<ManuscriptResponse>(`/manuscripts/${encodeURIComponent(manuscriptId)}/revisions`, {
      method: "POST",
      body: JSON.stringify({ instructions, mode }),
    }, 45_000),
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.detail;
  if (error instanceof DOMException && error.name === "AbortError") return "请求超时，请检查后端运行状态";
  if (error instanceof Error) return error.message;
  return "发生未知错误";
}
