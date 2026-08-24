from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from hashlib import sha256
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:16]}"


def stable_id(prefix: str, *parts: object) -> str:
    """Build a content-addressed ID for replay-safe domain artifacts."""

    payload = "\x1f".join(str(part) for part in parts).encode("utf-8")
    return f"{prefix}_{sha256(payload).hexdigest()[:16]}"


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


class PaperVersionKind(StrEnum):
    UNKNOWN = "unknown"
    PREPRINT = "preprint"
    ACCEPTED_MANUSCRIPT = "accepted_manuscript"
    VERSION_OF_RECORD = "version_of_record"
    CORRECTED_VERSION = "corrected_version"


class IdeaRelation(StrEnum):
    SUPPORTS = "supports"
    CONFLICTS = "conflicts"
    ORTHOGONAL = "orthogonal"
    INCOMPARABLE = "incomparable"
    UNKNOWN = "unknown"


class ReadingReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    NEEDS_REVISION = "needs_revision"
    REJECTED = "rejected"


class DocumentFormat(StrEnum):
    PDF = "pdf"
    TEXT = "text"
    ABSTRACT = "abstract"
    METADATA = "metadata"


class DocumentParseStatus(StrEnum):
    PARSED = "parsed"
    PARTIAL = "partial"
    METADATA_ONLY = "metadata_only"
    MISSING = "missing"
    MALFORMED = "malformed"
    EMPTY = "empty"
    ENCRYPTED = "encrypted"
    OCR_REQUIRED = "ocr_required"
    UNSUPPORTED = "unsupported"


class ReadingSourceScope(StrEnum):
    LEGACY = "legacy"
    FULL_TEXT = "full_text"
    ABSTRACT = "abstract"
    METADATA = "metadata"


class ReaderDiagnosticCode(StrEnum):
    PAPER_RECORD_MISSING = "paper_record_missing"
    FULL_TEXT_MISSING = "full_text_missing"
    UNSUPPORTED_MEDIA = "unsupported_media"
    DOCUMENT_TOO_LARGE = "document_too_large"
    MALFORMED_DOCUMENT = "malformed_document"
    EMPTY_TEXT = "empty_text"
    ENCRYPTED_PDF = "encrypted_pdf"
    OCR_REQUIRED = "ocr_required"
    PARTIAL_PARSE = "partial_parse"
    TEXT_DECODE_REPLACED = "text_decode_replaced"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    LOCATOR_VALIDATION_FAILED = "locator_validation_failed"
    INVALIDATED_EVIDENCE = "invalidated_evidence"
    LLM_EXTRACTION_FAILED = "llm_extraction_failed"


class EvidenceRelation(StrEnum):
    SUPPORTS = "supports"
    REFUTES = "refutes"
    MENTIONS = "mentions"


class ReaderDiagnostic(BaseModel):
    diagnostic_id: str = Field(default_factory=lambda: new_id("reader_diag"))
    project_id: str
    paper_id: str
    code: ReaderDiagnosticCode
    stage: str = Field(max_length=100)
    message: str = Field(max_length=2000)
    document_id: str | None = None
    source_uri: str | None = None
    source_checksum: str | None = None
    retryable: bool = False
    resolution: str = Field(default="", max_length=1000)
    affected_pages: list[int] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class SourceLocator(BaseModel):
    document_id: str
    document_checksum: str
    block_id: str
    block_ordinal: int = Field(ge=0)
    page_number: int | None = Field(default=None, ge=1)
    section: str | None = Field(default=None, max_length=500)
    figure_label: str | None = Field(default=None, max_length=100)
    table_label: str | None = Field(default=None, max_length=100)
    start_offset: int | None = Field(default=None, ge=0)
    end_offset: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def offsets_are_ordered(self) -> SourceLocator:
        if (self.start_offset is None) != (self.end_offset is None):
            raise ValueError("locator offsets must either both be present or both be absent")
        if (
            self.start_offset is not None
            and self.end_offset is not None
            and self.end_offset < self.start_offset
        ):
            raise ValueError("locator end_offset precedes start_offset")
        return self


class DocumentBlock(BaseModel):
    block_id: str
    project_id: str
    paper_id: str
    document_id: str
    ordinal: int = Field(ge=0)
    text: str = Field(min_length=1)
    text_checksum: str
    page_number: int | None = Field(default=None, ge=1)
    section: str | None = Field(default=None, max_length=500)


class ParsedDocument(BaseModel):
    document_id: str
    project_id: str
    paper_id: str
    format: DocumentFormat
    checksum: str
    status: DocumentParseStatus
    source_scope: ReadingSourceScope
    source_uri: str | None = None
    parser_name: str
    parser_version: str
    block_ids: list[str] = Field(default_factory=list)
    page_count: int | None = Field(default=None, ge=0)
    character_count: int = Field(default=0, ge=0)
    diagnostic_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class ClaimEvidenceBinding(BaseModel):
    evidence_id: str
    relation: EvidenceRelation = EvidenceRelation.SUPPORTS
    locator: SourceLocator
    quote: str = Field(min_length=1, max_length=4000)
    quote_checksum: str
    comparison_fingerprint: str | None = None


class ReadingClaim(BaseModel):
    claim_id: str
    kind: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=2000)
    status: ClaimStatus = ClaimStatus.UNKNOWN
    bindings: list[ClaimEvidenceBinding] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def decided_claims_require_evidence(self) -> ReadingClaim:
        if self.status in {ClaimStatus.SUPPORTED, ClaimStatus.REFUTED} and not self.bindings:
            raise ValueError("supported or refuted reading claims require evidence bindings")
        if self.status == ClaimStatus.SUPPORTED and any(
            binding.relation != EvidenceRelation.SUPPORTS for binding in self.bindings
        ):
            raise ValueError("supported reading claims require supporting evidence bindings")
        if self.status == ClaimStatus.REFUTED and any(
            binding.relation != EvidenceRelation.REFUTES for binding in self.bindings
        ):
            raise ValueError("refuted reading claims require refuting evidence bindings")
        return self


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
    source_locators: list[SourceLocator] = Field(default_factory=list)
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
    version: PaperVersionKind = PaperVersionKind.UNKNOWN
    version_label: str | None = Field(default=None, max_length=200)
    full_text_path: str | None = None
    retrieved_at: datetime = Field(default_factory=utc_now)


class CanonicalCitation(BaseModel):
    source_paper_id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=2000)
    title: str = Field(min_length=1, max_length=1000)
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    url: str | None = None


class ReadingAccessSnapshot(BaseModel):
    """Read-only projection of M05's paper_open_access record."""

    record_available: bool = False
    record_kind: Literal["paper_open_access"] = "paper_open_access"
    record_id: str | None = Field(default=None, max_length=200)
    status: Literal[
        "open_access",
        "no_open_fulltext_found",
        "unknown",
    ] = "unknown"
    fulltext_url: str | None = None
    license: str | None = None
    source: str | None = None
    checked_sources: list[str] = Field(default_factory=list)
    diagnostics: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def open_access_requires_a_location(self) -> ReadingAccessSnapshot:
        if self.status == "open_access" and not self.fulltext_url:
            raise ValueError("open_access records require fulltext_url")
        if self.status != "open_access" and (self.fulltext_url or self.license):
            raise ValueError("non-open access records cannot claim a location or license")
        if (
            self.record_available
            and self.status == "no_open_fulltext_found"
            and not self.checked_sources
            and not self.diagnostics
        ):
            raise ValueError(
                "no_open_fulltext_found requires checked_sources or diagnostics"
            )
        if not self.record_available and self.status != "unknown":
            raise ValueError("missing access records must have unknown status")
        if self.record_available and not self.record_id:
            raise ValueError("available access records require record_id")
        if not self.record_available and self.record_id is not None:
            raise ValueError("missing access records cannot claim a record_id")
        return self


class ReadingGap(BaseModel):
    kind: str = Field(default="unspecified", min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=2000)
    reason: str = Field(min_length=1, max_length=2000)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str] = Field(default_factory=list)


class FollowUpReference(BaseModel):
    citation_text: str = Field(min_length=1, max_length=2000)
    identifier: str | None = Field(default=None, max_length=500)
    reason: str = Field(min_length=1, max_length=1000)
    evidence_ids: list[str] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class ReaderInnovationInference(BaseModel):
    statement: str = Field(min_length=1, max_length=2000)
    rationale: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    status: ClaimStatus = ClaimStatus.HYPOTHESIS


class IdeaRelationAssessment(BaseModel):
    compared_idea: str = Field(default="", max_length=2000)
    compared_idea_fingerprint: str | None = None
    relation: IdeaRelation = IdeaRelation.UNKNOWN
    status: ClaimStatus = ClaimStatus.UNKNOWN
    rationale: str = Field(default="", max_length=2000)
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0, ge=0, le=1)

    @model_validator(mode="after")
    def decided_relations_require_evidence(self) -> IdeaRelationAssessment:
        if self.compared_idea:
            expected = stable_id("idea", self.compared_idea)
            if self.compared_idea_fingerprint != expected:
                raise ValueError("idea relation fingerprint does not match compared_idea")
        elif self.compared_idea_fingerprint is not None:
            raise ValueError("empty compared_idea cannot have a fingerprint")
        if self.relation != IdeaRelation.UNKNOWN and (
            not self.evidence_ids or not self.compared_idea
        ):
            raise ValueError("decided idea relations require idea and evidence")
        if self.relation == IdeaRelation.UNKNOWN and self.status != ClaimStatus.UNKNOWN:
            raise ValueError("unknown idea relations must retain unknown status")
        if self.relation != IdeaRelation.UNKNOWN and self.status not in {
            ClaimStatus.HYPOTHESIS,
            ClaimStatus.SUPPORTED,
        }:
            raise ValueError("classified idea relations must be hypothesis or supported")
        return self


class ReadingReview(BaseModel):
    status: ReadingReviewStatus = ReadingReviewStatus.PENDING
    evidence_ids: list[str] = Field(default_factory=list)
    reviewer: str | None = Field(default=None, max_length=200)
    notes: str = Field(default="", max_length=2000)
    reviewed_at: datetime | None = None

    @model_validator(mode="after")
    def completed_reviews_require_a_reviewer(self) -> ReadingReview:
        if self.status != ReadingReviewStatus.PENDING and (
            not self.reviewer or self.reviewed_at is None or not self.evidence_ids
        ):
            raise ValueError(
                "completed reading reviews require evidence, reviewer, and reviewed_at"
            )
        return self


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
    schema_version: Literal["legacy", "standard_v1"] = "legacy"
    document_id: str | None = None
    document_checksum: str | None = None
    source_scope: ReadingSourceScope = ReadingSourceScope.LEGACY
    extraction_profile: str = "legacy"
    claims: list[ReadingClaim] = Field(default_factory=list)
    diagnostic_ids: list[str] = Field(default_factory=list)
    citation: CanonicalCitation | None = None
    paper_version: PaperVersionKind = PaperVersionKind.UNKNOWN
    paper_version_label: str | None = None
    access: ReadingAccessSnapshot = Field(default_factory=ReadingAccessSnapshot)
    full_text_hash: str | None = Field(
        default=None,
        pattern=r"^sha256:[0-9a-f]{64}$",
    )
    research_questions: list[ReadingClaim] = Field(default_factory=list)
    author_claims: list[ReadingClaim] = Field(default_factory=list)
    methods: list[ReadingClaim] = Field(default_factory=list)
    datasets: list[ReadingClaim] = Field(default_factory=list)
    baselines: list[ReadingClaim] = Field(default_factory=list)
    variables: list[ReadingClaim] = Field(default_factory=list)
    evaluation_metrics: list[ReadingClaim] = Field(default_factory=list)
    key_results: list[ReadingClaim] = Field(default_factory=list)
    applicability: list[ReadingClaim] = Field(default_factory=list)
    assumptions: list[ReadingClaim] = Field(default_factory=list)
    limitation_claims: list[ReadingClaim] = Field(default_factory=list)
    failure_cases: list[ReadingClaim] = Field(default_factory=list)
    reproducibility_resources: list[ReadingClaim] = Field(default_factory=list)
    missing_resources: list[ReadingGap] = Field(default_factory=list)
    idea_relation: IdeaRelationAssessment = Field(default_factory=IdeaRelationAssessment)
    author_claimed_innovations: list[ReadingClaim] = Field(default_factory=list)
    reader_inferred_innovations: list[ReaderInnovationInference] = Field(
        default_factory=list
    )
    unresolved_questions: list[ReadingGap] = Field(default_factory=list)
    follow_up_references: list[FollowUpReference] = Field(default_factory=list)
    review: ReadingReview = Field(default_factory=ReadingReview)

    @model_validator(mode="after")
    def standard_sections_preserve_lineage(self) -> ReadingCard:
        if self.citation is not None and self.citation.source_paper_id != self.paper_id:
            raise ValueError("citation source does not match reading-card paper")
        if self.access.record_available and self.access.record_id != self.paper_id:
            raise ValueError("access source does not match reading-card paper")
        if self.full_text_hash is not None and (
            self.source_scope != ReadingSourceScope.FULL_TEXT
            or self.full_text_hash != self.document_checksum
        ):
            raise ValueError("full_text_hash must identify the parsed full-text document")
        if self.schema_version == "standard_v1":
            if self.citation is None:
                raise ValueError("standard reading cards require a citation")
            if self.source_scope not in {
                ReadingSourceScope.FULL_TEXT,
                ReadingSourceScope.ABSTRACT,
            }:
                raise ValueError("standard reading cards require text or abstract provenance")
            if not self.document_id or not self.document_checksum:
                raise ValueError("standard reading cards require document provenance")
            if not self.claims or not self.evidence_ids:
                raise ValueError("standard reading cards require located claims and evidence")
            if not self.review.evidence_ids:
                raise ValueError("standard reading cards require evidence pending review")
            if (
                self.source_scope == ReadingSourceScope.FULL_TEXT
                and self.full_text_hash is None
            ):
                raise ValueError("standard full-text cards require full_text_hash")

            gap_kinds = {item.kind for item in self.unresolved_questions}
            requirements = (
                (self.research_questions, "research_question"),
                (self.author_claims, "author_claim"),
                (self.methods, "method"),
                (self.datasets, "dataset"),
                (self.baselines, "baseline"),
                (self.variables, "variable"),
                (self.evaluation_metrics, "evaluation_metric"),
                (self.key_results, "key_result"),
                (self.applicability, "applicability"),
                (self.assumptions, "assumption"),
                (self.limitation_claims, "limitation"),
                (self.failure_cases, "failure_case"),
                (self.author_claimed_innovations, "author_innovation"),
            )
            if any(not values and kind not in gap_kinds for values, kind in requirements):
                raise ValueError("standard reading-card sections require a value or typed gap")
            if any(values and kind in gap_kinds for values, kind in requirements):
                raise ValueError("standard reading-card values cannot retain matching typed gaps")
            if (
                not self.reproducibility_resources
                and not any(
                    item.kind == "reproducibility_resource"
                    for item in self.missing_resources
                )
            ):
                raise ValueError("standard reading cards require resource findings or gaps")
            if (
                self.idea_relation.relation == IdeaRelation.UNKNOWN
                and "idea_relation" not in gap_kinds
            ):
                raise ValueError("unknown idea relations require a typed gap")
            if (
                self.paper_version == PaperVersionKind.UNKNOWN
                and "paper_version" not in gap_kinds
            ):
                raise ValueError("unknown paper versions require a typed gap")
            if (
                (
                    not self.access.record_available
                    or self.access.status in {"unknown", "no_open_fulltext_found"}
                )
                and "access" not in gap_kinds
            ):
                raise ValueError("unknown access status requires a typed gap")
            if (
                self.access.status == "open_access"
                and self.access.license is None
                and "access_license" not in gap_kinds
            ):
                raise ValueError("missing open-access license requires a typed gap")
            if (
                self.source_scope == ReadingSourceScope.ABSTRACT
                and "full_text_hash" not in gap_kinds
            ):
                raise ValueError("abstract cards require a typed full-text hash gap")

        specialized_sections = (
            (self.research_questions, "research_question"),
            (self.author_claims, "author_claim"),
            (self.methods, "method"),
            (self.datasets, "dataset"),
            (self.baselines, "baseline"),
            (self.variables, "variable"),
            (self.evaluation_metrics, "evaluation_metric"),
            (self.key_results, "finding"),
            (self.applicability, "applicability"),
            (self.assumptions, "assumption"),
            (self.limitation_claims, "limitation"),
            (self.failure_cases, "failure_case"),
            (self.reproducibility_resources, "reproducibility_resource"),
            (self.author_claimed_innovations, "author_innovation"),
        )
        specialized = [claim for values, _ in specialized_sections for claim in values]
        claims_by_id = {claim.claim_id: claim for claim in self.claims}
        if len(claims_by_id) != len(self.claims):
            raise ValueError("reading-card claim IDs must be unique")
        if any(claims_by_id.get(claim.claim_id) != claim for claim in specialized):
            raise ValueError("standard reading-card sections must reuse exact card claims")
        if self.schema_version == "standard_v1" and any(
            {claim.claim_id for claim in values}
            != {
                claim.claim_id
                for claim in self.claims
                if claim.kind == expected_kind
            }
            for values, expected_kind in specialized_sections
        ):
            raise ValueError("standard reading-card claims must project into matching sections")
        if self.schema_version == "standard_v1" and any(
            claim.kind != expected_kind
            or claim.status != ClaimStatus.SUPPORTED
            or not claim.bindings
            or any(
                binding.relation != EvidenceRelation.SUPPORTS
                for binding in claim.bindings
            )
            for values, expected_kind in specialized_sections
            for claim in values
        ):
            raise ValueError(
                "standard reading-card values require matching kinds and decided evidence"
            )

        if self.schema_version == "standard_v1":
            for claim in self.claims:
                for binding in claim.bindings:
                    if (
                        binding.locator.document_id != self.document_id
                        or binding.locator.document_checksum != self.document_checksum
                    ):
                        raise ValueError("claim locator does not belong to the card document")
                    expected_quote_checksum = (
                        "sha256:" + sha256(binding.quote.encode("utf-8")).hexdigest()
                    )
                    if binding.quote_checksum != expected_quote_checksum:
                        raise ValueError("claim quote checksum mismatch")

            relation_claims = [
                claim for claim in self.claims if claim.kind.startswith("idea_relation:")
            ]
            if self.idea_relation.relation == IdeaRelation.UNKNOWN:
                if relation_claims:
                    raise ValueError("unknown idea relations cannot retain relation claims")
            else:
                expected_kind = f"idea_relation:{self.idea_relation.relation.value}"
                relation_evidence_ids = {
                    binding.evidence_id
                    for claim in relation_claims
                    for binding in claim.bindings
                }
                if (
                    len(relation_claims) != 1
                    or relation_claims[0].kind != expected_kind
                    or relation_claims[0].status != self.idea_relation.status
                    or relation_evidence_ids != set(self.idea_relation.evidence_ids)
                    or any(
                        binding.relation != EvidenceRelation.SUPPORTS
                        or binding.comparison_fingerprint
                        != self.idea_relation.compared_idea_fingerprint
                        for binding in relation_claims[0].bindings
                    )
                ):
                    raise ValueError("idea relation does not match its internal claim evidence")

        evidence_ids = set(self.evidence_ids)
        claim_evidence_ids = {
            binding.evidence_id
            for claim in self.claims
            for binding in claim.bindings
        }
        referenced_evidence_ids = {
            binding.evidence_id
            for claim in specialized
            for binding in claim.bindings
        }
        referenced_evidence_ids.update(self.idea_relation.evidence_ids)
        referenced_evidence_ids.update(self.review.evidence_ids)
        gap_evidence_ids = {
            evidence_id
            for item in [*self.unresolved_questions, *self.missing_resources]
            for evidence_id in item.evidence_ids
        }
        referenced_evidence_ids.update(gap_evidence_ids)
        derived_evidence_ids = set(self.idea_relation.evidence_ids)
        for item in self.reader_inferred_innovations:
            referenced_evidence_ids.update(item.evidence_ids)
            derived_evidence_ids.update(item.evidence_ids)
        for item in self.follow_up_references:
            referenced_evidence_ids.update(item.evidence_ids)
            derived_evidence_ids.update(item.evidence_ids)
        referenced_evidence_ids.update(claim_evidence_ids)
        if not referenced_evidence_ids.issubset(evidence_ids):
            raise ValueError("standard reading-card sections reference unknown evidence")
        review_required_evidence_ids = (
            claim_evidence_ids | gap_evidence_ids | derived_evidence_ids
        )
        if self.schema_version == "standard_v1" and not review_required_evidence_ids.issubset(
            set(self.review.evidence_ids)
        ):
            raise ValueError("pending review evidence must cover all card claims")
        return self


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
    document_id: str | None = None
    citations: list[ClaimEvidenceBinding] = Field(default_factory=list)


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
    parsed_document_ids: list[str] = Field(default_factory=list)
    reading_card_ids: list[str] = Field(default_factory=list)
    reader_cursor: int = Field(default=0, ge=0)
    reader_current_paper_id: str | None = None
    reader_completed_paper_ids: list[str] = Field(default_factory=list)
    reader_failed_paper_ids: list[str] = Field(default_factory=list)
    reader_diagnostic_ids: list[str] = Field(default_factory=list)
    innovation_ids: list[str] = Field(default_factory=list)
    work_package_ids: list[str] = Field(default_factory=list)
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
    request_release: bool = False


class ResumeRequest(BaseModel):
    approval: bool
    reviewer: str = Field(min_length=1, max_length=200)
    note: str = Field(default="", max_length=1000)
