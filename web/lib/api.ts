import type {
  ApiProblem,
  Brief,
  Capability,
  Evidence,
  IdeaMessage,
  Paper,
  Project,
  ProjectFile,
  ReadingCard,
  Review,
  Run,
  ScientificReviewArtifact,
  ScientificReviewCreate,
  ScientificReviewRun,
  Synthesis,
  VersionedArtifact,
} from "@/lib/types";

export class ApiError extends Error {
  constructor(
    public status: number,
    public problem: ApiProblem,
  ) {
    super(problem.message ?? problem.detail ?? `HTTP ${status}`);
  }
}

const MODEL_TASK_TIMEOUT_MS = 190_000;
const REVIEW_TASK_TIMEOUT_MS = 720_000;

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = 30_000): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  const isForm = init.body instanceof FormData;
  try {
    const response = await fetch(`/backend/api/v1${path}`, {
      ...init,
      headers: {
        ...(isForm ? {} : { "Content-Type": "application/json" }),
        ...init.headers,
      },
      signal: controller.signal,
    });
    if (!response.ok) {
      let problem: ApiProblem = { message: `HTTP ${response.status}` };
      try {
        problem = (await response.json()) as ApiProblem;
      } catch {
        // Preserve the status if an intermediary returns non-JSON content.
      }
      throw new ApiError(response.status, problem);
    }
    return (await response.json()) as T;
  } finally {
    window.clearTimeout(timer);
  }
}

function json(method: string, payload: unknown, key = crypto.randomUUID()): RequestInit {
  return {
    method,
    headers: { "Idempotency-Key": key },
    body: JSON.stringify(payload),
  };
}

export const api = {
  capabilities: () => request<Capability[]>("/capabilities"),
  projects: () => request<Project[]>("/projects"),
  project: (id: string) => request<Project>(`/projects/${id}`),
  createProject: (payload: Record<string, unknown>) =>
    request<Project>("/projects", json("POST", payload)),
  updateProject: (id: string, payload: Record<string, unknown>) =>
    request<Project>(`/projects/${id}`, json("PATCH", payload)),

  ideaMessages: (id: string) => request<IdeaMessage[]>(`/projects/${id}/idea/messages`),
  addIdeaMessage: (id: string, content: string, requestReply: boolean) =>
    request<{ user_message: IdeaMessage; assistant_message?: IdeaMessage; run_id?: string }>(
      `/projects/${id}/idea/messages`,
      json("POST", { content, request_reply: requestReply }),
      MODEL_TASK_TIMEOUT_MS,
    ),
  briefs: (id: string) => request<Brief[]>(`/projects/${id}/briefs`),
  createBrief: (id: string, payload: Record<string, unknown>) =>
    request<Brief>(`/projects/${id}/briefs`, json("POST", payload)),

  papers: (id: string) => request<Paper[]>(`/projects/${id}/papers`),
  importPaper: (id: string, payload: Record<string, unknown>) =>
    request<Paper>(`/projects/${id}/papers`, json("POST", payload)),
  search: (id: string, queries: string[]) =>
    request(`/projects/${id}/searches`, json("POST", { queries }), 60_000),
  upload: (id: string, file: File, license = "user_authorized", paperId?: string) => {
    const body = new FormData();
    body.append("file", file);
    body.append("license_name", license);
    if (paperId) body.append("paper_id", paperId);
    return request<ProjectFile>(`/projects/${id}/documents`, { method: "POST", body }, 60_000);
  },

  readingCards: (id: string) => request<ReadingCard[]>(`/projects/${id}/reading-cards`),
  createReadingCard: (id: string, paperId: string, researchQuestion: string) =>
    request<ReadingCard>(
      `/projects/${id}/reading-cards`,
      json("POST", { paper_id: paperId, research_question: researchQuestion }),
      MODEL_TASK_TIMEOUT_MS,
    ),
  syntheses: (id: string) => request<Synthesis[]>(`/projects/${id}/syntheses`),
  createSynthesis: (id: string, title: string, readingCardIds: string[]) =>
    request<Synthesis>(
      `/projects/${id}/syntheses`,
      json("POST", { title, reading_card_ids: readingCardIds }),
      MODEL_TASK_TIMEOUT_MS,
    ),
  reports: (id: string) => request<VersionedArtifact[]>(`/projects/${id}/reports`),
  createReport: (id: string, synthesisId: string, title: string) =>
    request<VersionedArtifact>(
      `/projects/${id}/reports`,
      json("POST", { synthesis_id: synthesisId, title }),
      MODEL_TASK_TIMEOUT_MS,
    ),
  approveReport: (reportId: string, approved: boolean, note: string) =>
    request<VersionedArtifact>(
      `/reports/${reportId}/approve`,
      json("POST", { approved, reviewer: "local-user", note }),
    ),
  manuscripts: (id: string) =>
    request<VersionedArtifact[]>(`/projects/${id}/manuscripts`),
  createManuscript: (id: string, reportId: string, venue: string) =>
    request<VersionedArtifact>(
      `/projects/${id}/manuscripts`,
      json("POST", { report_id: reportId, venue, article_type: "Article" }),
      MODEL_TASK_TIMEOUT_MS,
    ),
  reviseManuscript: (
    id: string,
    title: string,
    sections: Record<string, string>,
    note: string,
  ) =>
    request<VersionedArtifact>(
      `/manuscripts/${id}/versions`,
      json("POST", { title, sections, note }),
    ),
  approveManuscript: (id: string, approved: boolean, note: string) =>
    request<VersionedArtifact>(
      `/manuscripts/${id}/approve`,
      json("POST", { approved, reviewer: "local-user", note }),
    ),
  reviews: (id: string) => request<Review[]>(`/projects/${id}/reviews`),
  createReview: (id: string, targetType: string, targetId: string) =>
    request<Review>(
      `/projects/${id}/reviews`,
      json("POST", { target_type: targetType, target_id: targetId }),
    ),
  resolveFinding: (reviewId: string, findingId: string, status: string, note: string) =>
    request<Review>(
      `/reviews/${reviewId}/findings`,
      json("PATCH", { finding_id: findingId, status, note }),
    ),

  scientificReviews: (id: string) =>
    request<ScientificReviewRun[]>(`/projects/${id}/review-runs`),
  createScientificReview: (id: string, payload: ScientificReviewCreate) =>
    request<ScientificReviewRun>(
      `/projects/${id}/review-runs`,
      json("POST", payload),
      REVIEW_TASK_TIMEOUT_MS,
    ),
  scientificReviewArtifact: (id: string, runId: string, key: string) =>
    request<ScientificReviewArtifact>(
      `/projects/${id}/review-runs/${runId}/artifacts/${encodeURIComponent(key)}`,
    ),

  evidence: (id: string) => request<Evidence[]>(`/projects/${id}/evidence`),
  files: (id: string) => request<ProjectFile[]>(`/projects/${id}/files`),
  knowledge: (id: string, query: string) =>
    request<Array<{ kind: string; record_id: string; title: string; snippet: string }>>(
      `/projects/${id}/knowledge?q=${encodeURIComponent(query)}`,
    ),
  runs: (id: string) => request<Run[]>(`/projects/${id}/runs`),
  resumeRun: (id: string) => request(`/runs/${id}/resume`, { method: "POST" }, 60_000),
  cancelRun: (id: string) => request(`/runs/${id}/cancel`, { method: "POST" }),
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return [error.message, error.problem.resolution].filter(Boolean).join(" ");
  }
  if (error instanceof DOMException && error.name === "AbortError") {
    return "请求超时，任务没有被标记为成功。";
  }
  return error instanceof Error ? error.message : "发生未知错误。";
}
