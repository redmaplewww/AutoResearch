export type WorkspaceId =
  | "overview"
  | "idea"
  | "literature"
  | "reading"
  | "synthesis"
  | "report"
  | "manuscript"
  | "review"
  | "files"
  | "knowledge"
  | "settings";

export interface Project {
  project_id: string;
  title: string;
  description?: string;
  idea?: string;
  status: "active" | "archived";
  target_output?: string;
  profile?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface Capability {
  capability: "llm" | "network_search" | "database" | "project_files" | string;
  state: "available" | "configured" | "unavailable" | "unknown";
  configured: boolean;
  available: boolean | null;
  reason: string;
  resolution?: string | null;
}

export interface IdeaMessage {
  message_id: string;
  role: "user" | "assistant";
  content: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface Brief {
  brief_id: string;
  version: number;
  research_question: string;
  scope: string;
  confirmed: boolean;
  status: string;
}

export interface Paper {
  paper_id: string;
  title: string;
  abstract?: string;
  authors?: string[];
  year?: number;
  doi?: string;
  url?: string;
  source: string;
  license?: string;
  document_status?: string;
  full_text_page_count?: number;
  evidence_ids?: string[];
}

export interface ReadingCard {
  card_id?: string;
  reading_card_id?: string;
  paper_id: string;
  research_question: string;
  method?: string;
  setting?: string;
  data_or_setting?: string;
  findings?: string[];
  limitations?: string[];
  locators?: string[];
  evidence_ids?: string[];
}

export interface Synthesis {
  synthesis_id: string;
  title: string;
  themes: string[];
  conflicts: string[];
  gaps: string[];
  claims: Array<{ claim_id: string; text: string; paper_ids: string[]; single_source: boolean }>;
}

export interface VersionedArtifact {
  report_id?: string;
  manuscript_id?: string;
  title: string;
  version: number;
  status: string;
  sections: Record<string, string>;
  claim_ids: string[];
  venue?: string;
  parent_version_id?: string;
}

export interface Review {
  review_id: string;
  target_type: "report" | "manuscript";
  target_id: string;
  verdict: "pass" | "revise";
  findings: Array<{
    finding_id: string;
    severity: string;
    category: string;
    message: string;
    status: string;
    resolution_note?: string;
  }>;
}

export type ReviewRunMode =
  | "context_only"
  | "generate_only"
  | "generate_and_compare"
  | "compare_only";

export interface ScientificReviewRun {
  review_run_id: string;
  project_id: string;
  mode: ReviewRunMode;
  topic?: string;
  objective?: string;
  language?: string;
  audience?: string;
  writing_constraints?: string[];
  status: "pending" | "running" | "completed" | "failed";
  requested_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  artifacts: Record<string, string>;
  quality: Record<string, unknown>;
  model: Record<string, unknown>;
  error_type?: string | null;
  error_message?: string | null;
}

export interface ScientificReviewCreate {
  topic: string;
  objective: string;
  language: string;
  audience: string;
  writing_constraints: string[];
  mode: ReviewRunMode;
  corpus_relative_path: string;
  baseline_relative_path: string;
}

export interface ScientificReviewArtifact {
  review_run_id: string;
  key: string;
  relative_path: string;
  media_type: string;
  content: string;
}

export interface ResearchContextMemory {
  central_question: string;
  working_thesis: string;
  concepts: Array<{ name: string; aliases: string[]; source_ids: string[] }>;
  comparison_axes: string[];
  section_headings: string[];
  terminology: Record<string, string>;
  evidence_boundary: string;
  writing_constraints: string[];
}

export interface Run {
  run_id: string;
  task_type: string;
  status: string;
  blocker?: string | null;
  result_ref?: string | null;
  retry_of?: string | null;
  updated_at: string;
}

export interface Evidence {
  evidence_id: string;
  grade: string;
  title: string;
  claim: string;
  source_id?: string;
  locator?: string;
}

export interface ProjectFile {
  name?: string;
  filename?: string;
  relative_path: string;
  size?: number;
  checksum?: string;
  license?: string;
  paper_id?: string;
  parse_status?: string;
  page_count?: number;
}

export interface ApiProblem {
  code?: string;
  message?: string;
  detail?: string;
  retryable?: boolean;
  resolution?: string | null;
}
