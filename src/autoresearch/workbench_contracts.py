from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from autoresearch.contracts import ReviewRunMode, new_id, utc_now


class TaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    INPUT_REQUIRED = "input_required"
    BLOCKED = "blocked"
    FAILED = "failed"
    COMPLETED = "completed"
    CANCELED = "canceled"


class ArtifactStatus(StrEnum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    ACCEPTED = "accepted"
    SUPERSEDED = "superseded"


class CapabilityState(StrEnum):
    AVAILABLE = "available"
    CONFIGURED = "configured"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class CapabilityStatus(BaseModel):
    capability: str
    state: CapabilityState
    configured: bool
    available: bool | None = None
    checked_at: datetime = Field(default_factory=utc_now)
    reason: str
    resolution: str | None = None


class ProjectV2Create(BaseModel):
    project_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,63}$")
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    target_output: str = Field(default="research_report", pattern=r"^(research_report|manuscript)$")
    profile: str | None = Field(default=None, max_length=120)


class ProjectV2Update(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    status: str | None = Field(default=None, pattern=r"^(active|archived)$")


class IdeaMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    request_reply: bool = True


class IdeaMessage(BaseModel):
    message_id: str = Field(default_factory=lambda: new_id("idea_msg"))
    project_id: str
    role: str = Field(pattern=r"^(user|assistant)$")
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class ResearchBriefCreate(BaseModel):
    research_question: str = Field(min_length=1, max_length=2000)
    scope: str = Field(min_length=1, max_length=5000)
    non_goals: list[str] = Field(default_factory=list, max_length=20)
    audience: str = Field(default="researcher", max_length=500)
    constraints: list[str] = Field(default_factory=list, max_length=30)
    stop_conditions: list[str] = Field(default_factory=list, max_length=20)
    confirmed: bool = True


class ResearchBrief(BaseModel):
    brief_id: str = Field(default_factory=lambda: new_id("brief"))
    project_id: str
    version: int = Field(ge=1)
    research_question: str
    scope: str
    non_goals: list[str] = Field(default_factory=list)
    audience: str
    constraints: list[str] = Field(default_factory=list)
    stop_conditions: list[str] = Field(default_factory=list)
    confirmed: bool
    status: ArtifactStatus = ArtifactStatus.ACCEPTED
    created_at: datetime = Field(default_factory=utc_now)


class PaperImport(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    abstract: str = Field(default="", max_length=30000)
    authors: list[str] = Field(default_factory=list, max_length=100)
    year: int | None = Field(default=None, ge=1000, le=3000)
    doi: str | None = Field(default=None, max_length=300)
    url: str | None = Field(default=None, max_length=2000)
    source: str = Field(default="user_import", min_length=1, max_length=200)
    license: str = Field(default="metadata_only", max_length=200)


class SearchCreate(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=12)


class ReadingCardCreate(BaseModel):
    paper_id: str
    research_question: str = Field(min_length=1, max_length=2000)


class SynthesisCreate(BaseModel):
    title: str = Field(default="项目文献综合", min_length=1, max_length=300)
    reading_card_ids: list[str] = Field(min_length=1, max_length=100)


class DomainAnalysisCreate(BaseModel):
    paper_ids: list[str] = Field(min_length=1, max_length=50)


class PlaybookCreate(BaseModel):
    title: str = Field(default="领域研发工作流与经验沉淀", min_length=1, max_length=300)


class ReportCreate(BaseModel):
    synthesis_id: str
    title: str = Field(default="研究综合报告", min_length=1, max_length=300)


class ReportApproval(BaseModel):
    approved: bool
    reviewer: str = Field(min_length=1, max_length=200)
    note: str = Field(default="", max_length=2000)


class ManuscriptCreate(BaseModel):
    report_id: str
    venue: str = Field(min_length=1, max_length=300)
    article_type: str = Field(default="Article", max_length=120)


class ManuscriptRevisionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    sections: dict[str, str] = Field(min_length=3, max_length=40)
    note: str = Field(default="", max_length=2000)


class ReviewCreate(BaseModel):
    target_type: str = Field(pattern=r"^(report|manuscript)$")
    target_id: str


class ScientificReviewCreate(BaseModel):
    topic: str = Field(min_length=3, max_length=500)
    objective: str = Field(
        default="形成基于指定证据语料的学术综述",
        min_length=3,
        max_length=1000,
    )
    language: str = Field(default="zh-CN", min_length=2, max_length=30)
    audience: str = Field(default="相关领域科研读者", min_length=2, max_length=200)
    writing_constraints: list[str] = Field(default_factory=list, max_length=30)
    mode: ReviewRunMode = ReviewRunMode.GENERATE_ONLY
    corpus_relative_path: str = Field(
        default="02_literature/REVIEW_CORPUS.json",
        min_length=1,
        max_length=500,
    )
    baseline_relative_path: str = Field(
        default="05_writing/MANUSCRIPT_REVIEW.md",
        min_length=1,
        max_length=500,
    )


class ScientificReviewArtifact(BaseModel):
    review_run_id: str
    key: str
    relative_path: str
    media_type: str
    content: str


class FindingResolution(BaseModel):
    finding_id: str
    status: str = Field(pattern=r"^(resolved|wont_fix|open)$")
    note: str = Field(default="", max_length=2000)


class RunEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: new_id("run_event"))
    run_id: str
    project_id: str
    sequence: int = Field(ge=1)
    event_type: str
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class WorkbenchRun(BaseModel):
    run_id: str = Field(default_factory=lambda: new_id("wb_run"))
    project_id: str
    task_type: str
    status: TaskStatus = TaskStatus.RUNNING
    blocker: str | None = None
    result_ref: str | None = None
    request_payload: dict[str, Any] = Field(default_factory=dict)
    retry_of: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class WorkbenchErrorPayload(BaseModel):
    code: str
    message: str
    retryable: bool = False
    resolution: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
