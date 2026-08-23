from __future__ import annotations

import json
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:16]}"


def utc_now() -> datetime:
    return datetime.now(UTC)


class AgentId(StrEnum):
    ORCHESTRATOR = "orchestrator"
    PAPER_SEARCH = "paper_search"
    PAPER_READER = "paper_reader"
    WRITER = "writer"
    REVIEWER = "reviewer"


class LifecycleState(StrEnum):
    INTAKE = "intake"
    SCOPED = "scoped"
    LITERATURE_SEARCHED = "literature_searched"
    LITERATURE_READ = "literature_read"
    INNOVATION_REVIEWED = "innovation_reviewed"
    EXECUTION_PLANNED = "execution_planned"
    DRAFT_WRITTEN = "draft_written"
    DRAFT_REVIEWED = "draft_reviewed"
    RELEASE_PENDING = "release_pending"
    RELEASED = "released"
    WAITING_EVIDENCE = "waiting_evidence"
    WAITING_HUMAN = "waiting_human"
    REJECTED = "rejected"
    FAILED = "failed"


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    BLOCKED = "blocked"
    INTERRUPTED = "interrupted"
    COMPLETED = "completed"
    FAILED = "failed"


class GateStatus(StrEnum):
    PASS = "pass"
    REVISE = "revise"
    DENY = "deny"
    INTERRUPT = "interrupt"


class RiskLevel(StrEnum):
    L0 = "L0"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"


class EvidenceType(StrEnum):
    HUMAN = "human"
    PAPER = "paper"
    EXPERIMENT = "experiment"
    EXPERIENCE = "experience"
    KNOWLEDGE = "knowledge"
    SYSTEM = "system"


class EvidenceGrade(StrEnum):
    E0 = "E0"
    E1 = "E1"
    E2 = "E2"
    E3 = "E3"
    H3 = "H3"


class KnowledgePartition(StrEnum):
    PAPERS = "papers"
    EXPERIENCES = "experiences"
    KNOWLEDGE = "knowledge"
    PROFILES = "profiles"
    PROJECTS = "projects"


class ClaimStatus(StrEnum):
    UNKNOWN = "unknown"
    HYPOTHESIS = "hypothesis"
    SUPPORTED = "supported"
    REFUTED = "refuted"


class DataClassification(StrEnum):
    SYNTHETIC_FIXTURE = "synthetic_fixture"
    MD_TRAJECTORY_SUMMARY = "md_trajectory_summary"


class ExecutionStatus(StrEnum):
    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ArtifactRef(BaseModel):
    artifact_id: str
    kind: str
    uri: str | None = None
    checksum: str | None = None
    summary: str = Field(default="", max_length=500)


class EvidenceItem(BaseModel):
    evidence_id: str = Field(default_factory=lambda: new_id("ev"))
    project_id: str
    evidence_type: EvidenceType
    grade: EvidenceGrade
    title: str = Field(min_length=1, max_length=300)
    claim: str = Field(min_length=1, max_length=2000)
    source_uri: str | None = None
    source_id: str | None = None
    locator: str | None = None
    checksum: str | None = None
    independent_source: str = Field(min_length=1, max_length=300)
    valid: bool = True
    supersedes: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceBundle(BaseModel):
    project_id: str
    claim: str
    evidence_ids: list[str] = Field(default_factory=list)


class EvidenceInvalidationRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
    actor: str = Field(min_length=1, max_length=200)


class GateRequest(BaseModel):
    project_id: str
    operation: str
    risk_level: RiskLevel
    claim: str
    evidence_ids: list[str] = Field(default_factory=list)
    work_closed_loop: bool = False
    explicitly_rejected: bool = False
    human_approval: bool = False


class GateDecision(BaseModel):
    decision_id: str = Field(default_factory=lambda: new_id("gate"))
    project_id: str
    operation: str
    status: GateStatus
    risk_level: RiskLevel
    score: int = Field(ge=0, le=100)
    independent_sources: int = Field(ge=0)
    reasons: list[str]
    qualifying_evidence_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class HandoffEnvelope(BaseModel):
    handoff_id: str = Field(default_factory=lambda: new_id("handoff"))
    project_id: str
    run_id: str
    from_agent: AgentId
    to_agent: AgentId
    objective: str = Field(min_length=1, max_length=500)
    expected_output: str = Field(min_length=1, max_length=500)
    artifact_refs: list[ArtifactRef] = Field(default_factory=list, max_length=20)
    evidence_ids: list[str] = Field(default_factory=list, max_length=100)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    bounded_context: str = Field(default="", max_length=2000)
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def agents_must_differ(self) -> HandoffEnvelope:
        if self.from_agent == self.to_agent:
            raise ValueError("handoff sender and receiver must differ")
        return self


class HandoffResult(BaseModel):
    handoff_id: str
    accepted: bool
    output_refs: list[ArtifactRef] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    summary: str = Field(max_length=1000)
    blockers: list[str] = Field(default_factory=list)


class PaperRecord(BaseModel):
    paper_id: str = Field(default_factory=lambda: new_id("paper"))
    project_id: str
    title: str
    abstract: str = ""
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    url: str | None = None
    source: str
    source_record_id: str | None = None
    full_text_path: str | None = None
    retrieved_at: datetime = Field(default_factory=utc_now)


class ReadingCard(BaseModel):
    card_id: str = Field(default_factory=lambda: new_id("card"))
    project_id: str
    paper_id: str
    research_question: str
    method: str
    data_or_setting: str
    findings: list[str]
    limitations: list[str]
    locators: list[str]
    evidence_ids: list[str]
    confidence: float = Field(ge=0, le=1)


class PaperQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ReadingAnswer(BaseModel):
    answer_id: str = Field(default_factory=lambda: new_id("answer"))
    project_id: str
    paper_id: str
    question: str
    answer: str
    locators: list[str]
    evidence_ids: list[str]
    confidence: float = Field(ge=0, le=1)
    unresolved: bool = False


class InnovationCandidate(BaseModel):
    innovation_id: str = Field(default_factory=lambda: new_id("innovation"))
    project_id: str
    statement: str
    rationale: str
    differentiators: list[str]
    evidence_ids: list[str]
    status: ClaimStatus = ClaimStatus.UNKNOWN
    falsification_test: str


class WorkPackage(BaseModel):
    work_package_id: str = Field(default_factory=lambda: new_id("wp"))
    project_id: str
    title: str
    objective: str
    tasks: list[str]
    expected_artifacts: list[str]
    acceptance_checks: list[str]
    dependencies: list[str] = Field(default_factory=list)
    status: str = "planned"
    evidence_ids: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class WorkPackageUpdate(BaseModel):
    status: str = Field(pattern=r"^(planned|in_progress|blocked|completed)$")
    evidence_ids: list[str] = Field(default_factory=list)
    note: str = Field(default="", max_length=2000)


class DuctileDamageObservation(BaseModel):
    strain: float = Field(ge=0, le=10)
    stress_gpa: float = Field(ge=-1000, le=1000)
    dislocation_density_m2: float | None = Field(default=None, ge=0)
    void_fraction: float | None = Field(default=None, ge=0, le=1)
    centrosymmetry: float | None = Field(default=None, ge=0)


class MetalDamageAnalysisInput(BaseModel):
    material: str = Field(min_length=1, max_length=120)
    temperature_k: float = Field(gt=0, le=10000)
    strain_rate_s: float = Field(gt=0)
    loading_mode: str = Field(default="uniaxial_tension", max_length=80)
    data_classification: DataClassification = DataClassification.SYNTHETIC_FIXTURE
    source_uri: str | None = Field(default=None, max_length=1000)
    source_checksum: str | None = Field(
        default=None,
        pattern=r"^sha256:[0-9a-f]{64}$",
    )
    observations: list[DuctileDamageObservation] = Field(min_length=5, max_length=10000)

    @model_validator(mode="after")
    def real_summary_requires_provenance(self) -> MetalDamageAnalysisInput:
        if (
            self.data_classification == DataClassification.MD_TRAJECTORY_SUMMARY
            and (not self.source_uri or not self.source_checksum)
        ):
            raise ValueError(
                "md_trajectory_summary requires source_uri and a sha256 source_checksum"
            )
        return self


class RunManifestCreate(BaseModel):
    project_id: str
    work_package_id: str | None = None
    research_run_id: str | None = None
    profile: str = Field(default="metal_ductile_damage_v1", max_length=120)
    input_data: MetalDamageAnalysisInput
    random_seed: int = Field(default=0, ge=0, le=2**31 - 1)
    parameters: dict[str, float | int | str | bool] = Field(default_factory=dict, max_length=50)
    idempotency_key: str = Field(min_length=8, max_length=200, pattern=r"^[A-Za-z0-9._:-]+$")


class RunManifest(BaseModel):
    manifest_id: str = Field(default_factory=lambda: new_id("manifest"))
    project_id: str
    work_package_id: str | None = None
    research_run_id: str | None = None
    profile: str
    data_classification: DataClassification
    input_checksum: str
    source_uri: str | None = None
    source_checksum: str | None = None
    random_seed: int
    parameters: dict[str, float | int | str | bool] = Field(default_factory=dict)
    environment: dict[str, str] = Field(default_factory=dict)
    idempotency_key: str
    status: ExecutionStatus = ExecutionStatus.PLANNED
    execution_id: str | None = None
    output_artifacts: list[ArtifactRef] = Field(default_factory=list)
    validation: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class ExecutionRecord(BaseModel):
    execution_id: str = Field(default_factory=lambda: new_id("execution"))
    manifest_id: str
    project_id: str
    status: ExecutionStatus
    actual_execution: bool = True
    started_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None
    metrics: dict[str, float | int | str | list[str]] = Field(default_factory=dict)
    artifact_refs: list[ArtifactRef] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    validation: list[str] = Field(default_factory=list)
    error_type: str | None = None
    error_message: str | None = Field(default=None, max_length=1000)


class Manuscript(BaseModel):
    manuscript_id: str = Field(default_factory=lambda: new_id("manuscript"))
    project_id: str
    title: str
    sections: dict[str, str]
    evidence_ids: list[str]
    unresolved_gaps: list[str] = Field(default_factory=list)
    release_ready: bool = False
    parent_manuscript_id: str | None = None
    revision_note: str | None = None
    generation_mode: str = "offline_blocked"
    writing_skill: dict[str, str] | None = None
    generation_receipt_id: str | None = None


class WritingPlanBundle(BaseModel):
    mode: str = Field(
        pattern=r"^(nature-article|nature-letter|portfolio-article|portfolio-letter)$"
    )
    manuscript_brief: str = Field(min_length=80)
    editorial_blueprint: str = Field(min_length=80)
    figure_claim_matrix: str = Field(min_length=40)
    paragraph_map: str = Field(min_length=40)
    issues_to_confirm: list[str] = Field(default_factory=list, max_length=50)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_shapes(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        payload = dict(value)
        aliases = {
            "manuscriptBrief": "manuscript_brief",
            "editorialBlueprint": "editorial_blueprint",
            "figureClaimMatrix": "figure_claim_matrix",
            "paragraphMap": "paragraph_map",
            "issuesToConfirm": "issues_to_confirm",
        }
        for source, target in aliases.items():
            if target not in payload and source in payload:
                payload[target] = payload[source]
        for key in (
            "manuscript_brief",
            "editorial_blueprint",
            "figure_claim_matrix",
            "paragraph_map",
        ):
            if key in payload and not isinstance(payload[key], str):
                payload[key] = json.dumps(payload[key], ensure_ascii=False, indent=2)
        raw_issues = payload.get("issues_to_confirm", [])
        if isinstance(raw_issues, list):
            payload["issues_to_confirm"] = [
                item.strip() if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
                for item in raw_issues
            ]
        return payload


class ManuscriptProseBundle(BaseModel):
    title: str = Field(min_length=5, max_length=300)
    sections: dict[str, str]
    issues_to_confirm: list[str] = Field(default_factory=list, max_length=50)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_shapes(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        payload = dict(value)
        if "issues_to_confirm" not in payload and "issuesToConfirm" in payload:
            payload["issues_to_confirm"] = payload["issuesToConfirm"]
        aliases = {
            "摘要": "Summary",
            "summary paragraph": "Summary",
            "abstract": "Summary",
            "引言": "Introduction",
            "introduction": "Introduction",
            "结果": "Results",
            "results": "Results",
            "讨论": "Discussion",
            "discussion": "Discussion",
            "方法": "Methods",
            "methods": "Methods",
            "数据可用性": "Data Availability",
            "data availability": "Data Availability",
            "代码可用性": "Code Availability",
            "code availability": "Code Availability",
            "图注": "Figure Legends",
            "figure legends": "Figure Legends",
            "参考文献": "References",
            "references": "References",
        }
        raw_sections = payload.get("sections")
        normalized: dict[str, str] = {}
        if isinstance(raw_sections, dict):
            for heading, body in raw_sections.items():
                target = aliases.get(str(heading).strip().casefold(), str(heading).strip())
                normalized[target] = (
                    body.strip()
                    if isinstance(body, str)
                    else json.dumps(body, ensure_ascii=False, indent=2)
                )
        if normalized:
            payload["sections"] = normalized
        raw_issues = payload.get("issues_to_confirm", [])
        if isinstance(raw_issues, list):
            payload["issues_to_confirm"] = [
                item.strip() if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
                for item in raw_issues
            ]
        return payload

    @model_validator(mode="after")
    def validate_sections(self) -> ManuscriptProseBundle:
        required = {
            "Summary",
            "Introduction",
            "Results",
            "Discussion",
            "Methods",
            "Data Availability",
            "Code Availability",
            "References",
            "Figure Legends",
        }
        missing = sorted(required - set(self.sections))
        if missing:
            raise ValueError(f"manuscript prose is missing sections: {', '.join(missing)}")
        if any(not body.strip() for body in self.sections.values()):
            raise ValueError("manuscript prose contains an empty section")
        return self


class WritingWorkflowBundle(BaseModel):
    mode: str = Field(
        pattern=r"^(nature-article|nature-letter|portfolio-article|portfolio-letter)$"
    )
    manuscript_brief: str = Field(min_length=80)
    editorial_blueprint: str = Field(min_length=80)
    figure_claim_matrix: str = Field(min_length=40)
    paragraph_map: str = Field(min_length=40)
    title: str = Field(min_length=5, max_length=300)
    sections: dict[str, str]
    issues_to_confirm: list[str] = Field(default_factory=list, max_length=50)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_shapes(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        payload = dict(value)
        aliases = {
            "manuscriptBrief": "manuscript_brief",
            "editorialBlueprint": "editorial_blueprint",
            "figureClaimMatrix": "figure_claim_matrix",
            "paragraphMap": "paragraph_map",
            "issuesToConfirm": "issues_to_confirm",
        }
        for source, target in aliases.items():
            if target not in payload and source in payload:
                payload[target] = payload[source]

        def markdown(value: Any) -> str:
            if isinstance(value, str):
                return value.strip()
            return json.dumps(value, ensure_ascii=False, indent=2)

        for key in (
            "manuscript_brief",
            "editorial_blueprint",
            "figure_claim_matrix",
            "paragraph_map",
        ):
            if key in payload:
                payload[key] = markdown(payload[key])

        section_aliases = {
            "摘要": "Summary",
            "summary paragraph": "Summary",
            "abstract": "Summary",
            "引言": "Introduction",
            "introduction": "Introduction",
            "结果": "Results",
            "results": "Results",
            "讨论": "Discussion",
            "discussion": "Discussion",
            "方法": "Methods",
            "methods": "Methods",
            "数据可用性": "Data Availability",
            "data availability": "Data Availability",
            "代码可用性": "Code Availability",
            "code availability": "Code Availability",
            "参考文献": "References",
            "references": "References",
        }
        raw_sections = payload.get("sections")
        normalized_sections: dict[str, str] = {}
        if isinstance(raw_sections, dict):
            for heading, body in raw_sections.items():
                target = section_aliases.get(str(heading).strip().casefold(), str(heading).strip())
                normalized_sections[target] = markdown(body)
        elif isinstance(raw_sections, list):
            for item in raw_sections:
                if not isinstance(item, dict):
                    continue
                heading = item.get("heading") or item.get("title") or item.get("name")
                body = item.get("body") or item.get("content") or item.get("text")
                if heading and body is not None:
                    target = section_aliases.get(
                        str(heading).strip().casefold(), str(heading).strip()
                    )
                    normalized_sections[target] = markdown(body)
        if normalized_sections:
            payload["sections"] = normalized_sections

        raw_issues = payload.get("issues_to_confirm", [])
        if isinstance(raw_issues, list):
            payload["issues_to_confirm"] = [markdown(item) for item in raw_issues]
        return payload

    @model_validator(mode="after")
    def validate_manuscript_sections(self) -> WritingWorkflowBundle:
        required = {
            "Summary",
            "Introduction",
            "Results",
            "Discussion",
            "Methods",
            "Data Availability",
            "Code Availability",
            "References",
            "Figure Legends",
        }
        missing = sorted(required - set(self.sections))
        if missing:
            raise ValueError(f"Nature writing bundle is missing sections: {', '.join(missing)}")
        if any(not body.strip() for body in self.sections.values()):
            raise ValueError("Nature writing bundle contains an empty manuscript section")
        return self


class ManuscriptRevisionRequest(BaseModel):
    instructions: str = Field(min_length=1, max_length=5000)
    mode: str = Field(default="revise", pattern=r"^(revise|polish)$")


class ReviewReport(BaseModel):
    review_id: str = Field(default_factory=lambda: new_id("review"))
    project_id: str
    target_id: str
    verdict: GateStatus
    findings: list[str]
    required_changes: list[str]
    checked_evidence_ids: list[str]


class WikiPage(BaseModel):
    page_id: str = Field(default_factory=lambda: new_id("wiki"))
    project_id: str | None = None
    partition: KnowledgePartition
    title: str
    body: str
    tags: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    level: int = Field(default=1, ge=0, le=3)
    created_at: datetime = Field(default_factory=utc_now)


class GraphEdge(BaseModel):
    edge_id: str = Field(default_factory=lambda: new_id("edge"))
    project_id: str | None = None
    partition: KnowledgePartition
    source_id: str
    relation: str
    target_id: str
    evidence_ids: list[str] = Field(default_factory=list)


class RetrievalHit(BaseModel):
    record_id: str
    partition: KnowledgePartition
    title: str
    snippet: str
    score: float
    evidence_ids: list[str] = Field(default_factory=list)
    retrieval_level: str


class UserProfileItem(BaseModel):
    profile_item_id: str = Field(default_factory=lambda: new_id("profile"))
    user_id: str
    key: str
    value: str
    confidence: float = Field(ge=0, le=1)
    source: str
    confirmed_by_user: bool = False
    evidence_ids: list[str] = Field(default_factory=list)


class ExperienceRecord(BaseModel):
    experience_id: str = Field(default_factory=lambda: new_id("exp"))
    project_id: str
    problem: str
    technique: str
    outcome: str
    grade: EvidenceGrade = EvidenceGrade.E0
    recurrence_count: int = Field(default=1, ge=1)
    evidence_ids: list[str] = Field(default_factory=list)
    promoted: bool = False


class EvolutionProposal(BaseModel):
    proposal_id: str = Field(default_factory=lambda: new_id("evo"))
    project_id: str
    problem: str
    proposed_change: str
    expected_benefit: str
    risks: list[str]
    evidence_ids: list[str]
    status: str = "proposed"
    human_approval_required: bool = True


class EvolutionReviewRequest(BaseModel):
    reviewer_approved: bool
    human_approved: bool = False
    note: str = Field(default="", max_length=2000)


class ExperiencePromotionRequest(BaseModel):
    reviewer_approved: bool
    human_approved: bool


class ProjectCreate(BaseModel):
    project_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,63}$")
    title: str = Field(min_length=1, max_length=200)
    idea: str = Field(default="", max_length=5000)


class ResearchState(BaseModel):
    schema_version: int = 1
    project_id: str
    run_id: str = Field(default_factory=lambda: new_id("run"))
    idea: str
    lifecycle_state: LifecycleState = LifecycleState.INTAKE
    run_status: RunStatus = RunStatus.PENDING
    request_release: bool = False
    search_queries: list[str] = Field(default_factory=list)
    seed_papers: list[dict[str, Any]] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    reading_card_ids: list[str] = Field(default_factory=list)
    innovation_ids: list[str] = Field(default_factory=list)
    work_package_ids: list[str] = Field(default_factory=list)
    execution_manifest_ids: list[str] = Field(default_factory=list)
    execution_run_ids: list[str] = Field(default_factory=list)
    manuscript_id: str | None = None
    review_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    gate_decision_ids: list[str] = Field(default_factory=list)
    handoff: dict[str, Any] | None = None
    diagnostics: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    last_agent: AgentId | None = None
    updated_at: datetime = Field(default_factory=utc_now)


class RunRequest(BaseModel):
    project_id: str
    idea: str = Field(min_length=1, max_length=5000)
    seed_papers: list[PaperRecord] = Field(default_factory=list)
    execution_input: MetalDamageAnalysisInput | None = None
    execution_idempotency_key: str | None = Field(
        default=None,
        min_length=8,
        max_length=200,
        pattern=r"^[A-Za-z0-9._:-]+$",
    )
    request_release: bool = False


class ResumeRequest(BaseModel):
    approval: bool
    reviewer: str = Field(min_length=1, max_length=200)
    note: str = Field(default="", max_length=1000)
