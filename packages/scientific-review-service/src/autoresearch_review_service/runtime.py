from __future__ import annotations

from datetime import datetime
from typing import Any

from autoresearch.agent_review import AgentReviewService, ScientificReviewSkillLoader
from autoresearch.config import Settings
from autoresearch.contracts import ReviewRunRecord, ReviewRunRequest, ReviewRunStatus, utc_now
from autoresearch.llm import LLMService
from autoresearch.project_service import ProjectService
from autoresearch.review_workflow_service import ReviewWorkflowService
from autoresearch.storage import RecordStore

from autoresearch_review_service.config import ReviewServiceSettings


class StandaloneReviewRuntime:
    """Independent runtime containing only the scientific-review service boundary."""

    def __init__(
        self,
        settings: ReviewServiceSettings | None = None,
        *,
        llm_settings: Settings | None = None,
        workflow: ReviewWorkflowService | None = None,
    ):
        self.settings = settings or ReviewServiceSettings()
        self.settings.ensure_runtime_dirs()
        self.llm_settings = llm_settings or Settings()
        self._provider_health = (
            "configured_not_probed" if self.llm_settings.llm_configured else "offline"
        )
        self._provider_checked_at: datetime | None = None

        if workflow is None:
            self.store = RecordStore(self.settings.db_path)
            self.projects = ProjectService(
                self.settings.projects_dir,
                self.settings.projects_dir / "_template",
                self.store,
            )
            self.llm = LLMService(self.llm_settings)
            self.workflow = ReviewWorkflowService(
                self.store,
                self.projects,
                AgentReviewService(self.llm),
            )
        else:
            self.workflow = workflow
            self.store = workflow.store
            self.projects = workflow.projects
            self.llm = workflow.generator.llm

    def run(self, request: ReviewRunRequest) -> ReviewRunRecord:
        record = self.workflow.run(request, actor="standalone-review-service")
        self._provider_checked_at = utc_now()
        if record.status == ReviewRunStatus.COMPLETED and record.model:
            self._provider_health = "healthy"
        elif record.status == ReviewRunStatus.FAILED:
            self._provider_health = "last_run_failed"
        return record

    def get(self, review_run_id: str) -> ReviewRunRecord | None:
        return self.workflow.get(review_run_id)

    def list(self, project_id: str) -> list[ReviewRunRecord]:
        return self.workflow.list(project_id)

    def doctor(self) -> dict[str, Any]:
        return {
            "ok": True,
            "service": "autoresearch-scientific-review",
            "version": "0.1.0",
            "execution": "synchronous_persisted",
            "provider": {
                "state": self._provider_health,
                "checked_at": (
                    self._provider_checked_at.isoformat()
                    if self._provider_checked_at is not None
                    else None
                ),
                "configured": self.llm_settings.llm_configured,
                "name": self.llm_settings.llm_provider,
                "model": self.llm_settings.llm_model,
            },
            "skill": ScientificReviewSkillLoader.safe_status(),
            "settings": self.settings.safe_summary(),
        }
