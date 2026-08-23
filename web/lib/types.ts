export type StageId = "idea" | "library" | "reader" | "writer" | "review";

export type ConnectionState = "checking" | "online" | "offline";

export type GateTone = "pass" | "blocked" | "unknown" | "review";

export interface ResearchMessage {
  id: string;
  role: "researcher" | "agent" | "system";
  author: string;
  time: string;
  body: string;
  tags?: string[];
}

export interface SeedPaper {
  paper_id: string;
  project_id: string;
  title: string;
  abstract: string;
  authors: string[];
  year?: number;
  doi?: string;
  url?: string;
  source: string;
  source_record_id?: string;
  status: "preview" | "queued" | "indexed" | "reading" | "reviewed";
  evidenceGrade: "E0" | "E1" | "E2";
  topics: string[];
}

export interface ManuscriptSection {
  id: string;
  label: string;
  shortLabel: string;
  body: string;
  citations: number;
  gaps: number;
}

export interface BackendHealth {
  ok: boolean;
  version: string;
  agents: string[];
  [key: string]: unknown;
}

export interface ResearchRun {
  run_id: string;
  project_id: string;
  status: string;
  interrupts: Array<Record<string, unknown>>;
  state: {
    lifecycle_state?: string;
    paper_ids?: string[];
    reading_card_ids?: string[];
    manuscript_id?: string | null;
    evidence_ids?: string[];
    blockers?: string[];
    diagnostics?: string[];
    [key: string]: unknown;
  };
}

export interface ManuscriptResponse {
  manuscript_id: string;
  project_id: string;
  title: string;
  sections: Record<string, string>;
  evidence_ids: string[];
  unresolved_gaps: string[];
  release_ready: boolean;
  parent_manuscript_id?: string | null;
  revision_note?: string | null;
}

export interface ReadingAnswer {
  answer_id: string;
  paper_id: string;
  question: string;
  answer: string;
  locators: string[];
  evidence_ids: string[];
  confidence: number;
  unresolved: boolean;
}
