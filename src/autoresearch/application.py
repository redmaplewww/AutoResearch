from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from autoresearch.agent_review import AgentReviewService, ScientificReviewSkillLoader
from autoresearch.agents import (
    OrchestratorAgent,
    PaperReaderAgent,
    PaperSearchAgent,
    ReviewerAgent,
    WriterAgent,
)
from autoresearch.config import Settings, get_settings
from autoresearch.contracts import (
    EvidenceItem,
    EvolutionProposal,
    ExecutionRecord,
    ExperienceRecord,
    Manuscript,
    ManuscriptRevisionRequest,
    ProjectCreate,
    ReadingAnswer,
    ResearchState,
    ResumeRequest,
    ReviewRunRecord,
    ReviewRunRequest,
    RunManifest,
    RunManifestCreate,
    RunRequest,
    RunStatus,
    UserProfileItem,
    WorkPackage,
    WorkPackageUpdate,
    new_id,
)
from autoresearch.domain_understanding import DomainUnderstandingService
from autoresearch.evidence import EvidenceService
from autoresearch.evolution_service import EvolutionService, ExperienceService
from autoresearch.execution_service import ExecutionService
from autoresearch.gates import GateService
from autoresearch.graph import build_research_graph
from autoresearch.handoffs import HandoffService
from autoresearch.knowledge import KnowledgeService
from autoresearch.llm import LLMService
from autoresearch.profile_service import UserProfileService
from autoresearch.project_service import ProjectService
from autoresearch.reader_service import PaperReaderService
from autoresearch.review_client import RemoteReviewWorkflowClient, ReviewWorkflowBackend
from autoresearch.review_workflow_service import ReviewWorkflowService
from autoresearch.search_service import PaperSearchService
from autoresearch.state_machine import StateMachine
from autoresearch.storage import RecordStore
from autoresearch.workbench_service import WorkbenchService
from autoresearch.writing_service import WritingService
from autoresearch.writing_skill import NatureWritingSkillLoader


class AutoResearchApplication:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.settings.ensure_runtime_dirs()
        self.store = RecordStore(self.settings.db_path)
        self.evidence = EvidenceService(self.store)
        self.gates = GateService(self.evidence, self.store)
        self.knowledge = KnowledgeService(self.store)
        self.handoffs = HandoffService(self.store)
        self.state_machine = StateMachine()
        self.llm = LLMService(self.settings)
        self.review_writing = AgentReviewService(self.llm)
        self.projects = ProjectService(
            self.settings.projects_dir,
            self.settings.template_dir,
            self.store,
        )
        self.review_workflow: ReviewWorkflowBackend
        if self.settings.review_service_url:
            self.review_workflow = RemoteReviewWorkflowClient(
                self.settings.review_service_url,
                timeout_seconds=self.settings.review_service_timeout_seconds,
            )
        else:
            self.review_workflow = ReviewWorkflowService(
                self.store,
                self.projects,
                self.review_writing,
            )
        self.search = PaperSearchService(
            self.store,
            self.evidence,
            self.knowledge,
            network_enabled=self.settings.network_enabled,
        )
        self.reader = PaperReaderService(self.store, self.evidence, self.knowledge, self.llm)
        self.nature_writing_skill = NatureWritingSkillLoader.load(self.settings)
        self.writing = WritingService(
            self.store,
            self.evidence,
            self.settings.projects_dir,
            self.llm,
            self.nature_writing_skill,
        )
        self.profile = UserProfileService(self.store, self.knowledge)
        self.experiences = ExperienceService(self.store, self.knowledge)
        self.evolution = EvolutionService(self.store)
        self.execution = ExecutionService(
            self.store,
            self.evidence,
            self.settings.projects_dir,
        )
        self.workbench = WorkbenchService(self)
        self.domain = DomainUnderstandingService(self.workbench)

        self.orchestrator_agent = OrchestratorAgent(
            self.store,
            self.evidence,
            self.handoffs,
            self.state_machine,
            self.llm,
        )
        self.paper_search_agent = PaperSearchAgent(
            self.search,
            self.evidence,
            self.handoffs,
            self.state_machine,
        )
        self.paper_reader_agent = PaperReaderAgent(
            self.store,
            self.reader,
            self.handoffs,
            self.state_machine,
        )
        self.writer_agent = WriterAgent(
            self.store,
            self.writing,
            self.review_workflow,
            self.handoffs,
            self.state_machine,
        )
        self.reviewer_agent = ReviewerAgent(
            self.store,
            self.gates,
            self.handoffs,
            self.state_machine,
        )
        self.agents = {
            self.orchestrator_agent.agent_id: self.orchestrator_agent,
            self.paper_search_agent.agent_id: self.paper_search_agent,
            self.paper_reader_agent.agent_id: self.paper_reader_agent,
            self.writer_agent.agent_id: self.writer_agent,
            self.reviewer_agent.agent_id: self.reviewer_agent,
        }

        self._checkpoint_connection = sqlite3.connect(
            self.settings.checkpoint_path,
            check_same_thread=False,
        )
        self._checkpointer = SqliteSaver(self._checkpoint_connection)
        self.graph = build_research_graph(
            orchestrator=self.orchestrator_agent,
            paper_search=self.paper_search_agent,
            paper_reader=self.paper_reader_agent,
            writer=self.writer_agent,
            reviewer=self.reviewer_agent,
            execution=self.execution,
            evidence=self.evidence,
            gates=self.gates,
            state_machine=self.state_machine,
            checkpointer=self._checkpointer,
        )
        self._graph_lock = threading.RLock()

    @staticmethod
    def _interrupts(result: dict[str, Any]) -> list[dict[str, Any]]:
        values = result.get("__interrupt__", [])
        output = []
        for value in values:
            payload = getattr(value, "value", value)
            output.append(payload if isinstance(payload, dict) else {"value": str(payload)})
        return output

    def _save_run(
        self,
        state: dict[str, Any],
        *,
        interrupts: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        state = {key: value for key, value in state.items() if key != "__interrupt__"}
        interrupted = bool(interrupts)
        status = RunStatus.INTERRUPTED.value if interrupted else state.get("run_status")
        record = {
            "run_id": state["run_id"],
            "project_id": state["project_id"],
            "status": status,
            "state": state,
            "interrupts": interrupts or [],
        }
        self.store.put(
            "run",
            state["run_id"],
            record,
            project_id=state["project_id"],
            partition="runs",
        )
        self.store.append_event(
            "run.checkpointed",
            {
                "run_id": state["run_id"],
                "status": status,
                "lifecycle_state": state.get("lifecycle_state"),
            },
            project_id=state["project_id"],
            actor="application",
        )
        self.projects.sync_run_projection(record)
        return record

    def create_project(self, request: ProjectCreate, *, owner: str = "user") -> dict[str, Any]:
        path = self.projects.create(request, owner=owner)
        return {"project_id": request.project_id, "path": str(path), "status": "active"}

    def run(self, request: RunRequest) -> dict[str, Any]:
        if self.projects.get(request.project_id) is None:
            raise KeyError(f"unknown project: {request.project_id}")
        state = ResearchState(
            project_id=request.project_id,
            idea=request.idea,
            request_release=request.request_release,
            seed_papers=[
                paper.model_copy(update={"project_id": request.project_id}).model_dump(mode="json")
                for paper in request.seed_papers
            ],
            run_status=RunStatus.RUNNING,
        )
        if request.execution_input is not None:
            manifest = self.execution.create_manifest(
                RunManifestCreate(
                    project_id=request.project_id,
                    research_run_id=state.run_id,
                    input_data=request.execution_input,
                    idempotency_key=(
                        request.execution_idempotency_key or f"{state.run_id}:source-result-v1"
                    ),
                )
            )
            state = state.model_copy(update={"execution_manifest_ids": [manifest.manifest_id]})
        config = {"configurable": {"thread_id": state.run_id}}
        self.store.append_event(
            "run.started",
            {"run_id": state.run_id, "idea": state.idea},
            project_id=state.project_id,
            actor="user",
        )
        with self._graph_lock:
            result = self.graph.invoke(state.model_dump(mode="json"), config=config)
        interrupts = self._interrupts(result)
        return self._save_run(result, interrupts=interrupts)

    def resume(self, run_id: str, request: ResumeRequest) -> dict[str, Any]:
        existing = self.get_run(run_id)
        if existing is None:
            raise KeyError(run_id)
        if not existing["interrupts"]:
            raise ValueError("run is not waiting for a human interrupt")
        config = {"configurable": {"thread_id": run_id}}
        with self._graph_lock:
            result = self.graph.invoke(
                Command(resume=request.model_dump(mode="json")),
                config=config,
            )
        interrupts = self._interrupts(result)
        return self._save_run(result, interrupts=interrupts)

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.store.get("run", run_id)

    def graph_state(self, run_id: str) -> dict[str, Any]:
        config = {"configurable": {"thread_id": run_id}}
        with self._graph_lock:
            snapshot = self.graph.get_state(config)
        return {
            "values": dict(snapshot.values),
            "next": list(snapshot.next),
            "checkpoint": snapshot.config,
            "interrupts": [
                getattr(interrupt_item, "value", str(interrupt_item))
                for task in snapshot.tasks
                for interrupt_item in task.interrupts
            ],
        }

    def add_evidence(self, item: EvidenceItem, *, actor: str = "user") -> EvidenceItem:
        return self.evidence.add(item, actor=actor)

    def record_profile(self, item: UserProfileItem) -> UserProfileItem:
        return self.profile.record(item)

    def record_experience(self, item: ExperienceRecord) -> ExperienceRecord:
        return self.experiences.record(item)

    def update_work_package(self, work_package_id: str, update: WorkPackageUpdate) -> WorkPackage:
        return self.execution.update_work_package(work_package_id, update)

    def create_run_manifest(self, request: RunManifestCreate) -> RunManifest:
        return self.execution.create_manifest(request)

    def execute_manifest(self, manifest_id: str) -> ExecutionRecord:
        return self.execution.execute(manifest_id)

    def revise_manuscript(
        self, manuscript_id: str, request: ManuscriptRevisionRequest
    ) -> Manuscript:
        return self.writer_agent.revise(
            manuscript_id,
            request.instructions,
            mode=request.mode,
        )

    def get_manuscript(self, manuscript_id: str) -> Manuscript | None:
        return self.writing.get(manuscript_id)

    def run_scientific_review(self, request: ReviewRunRequest) -> ReviewRunRecord:
        return self.writer_agent.run_scientific_review(request)

    def get_review_run(self, review_run_id: str) -> ReviewRunRecord | None:
        return self.review_workflow.get(review_run_id)

    def list_review_runs(self, project_id: str) -> list[ReviewRunRecord]:
        return self.review_workflow.list(project_id)

    def answer_paper(self, paper_id: str, question: str) -> ReadingAnswer:
        return self.reader.answer_question(paper_id, question)

    def propose_evolution(self, proposal: EvolutionProposal) -> EvolutionProposal:
        return self.evolution.propose(proposal)

    def doctor(self) -> dict[str, Any]:
        return {
            "ok": True,
            "version": "0.2.0.dev0",
            "python_profile": "3.12+",
            "agents": [agent_id.value for agent_id in self.agents],
            "agent_count": len(self.agents),
            "settings": self.settings.safe_summary(),
            "nature_writing_skill": NatureWritingSkillLoader.safe_status(self.settings),
            "scientific_review_skill": ScientificReviewSkillLoader.safe_status(),
            "scientific_review_backend": {
                **self.review_workflow.safe_status(),
                "entry_agent": self.writer_agent.agent_id.value,
                "execution": "synchronous_persisted",
            },
            "projects_dir_exists": Path(self.settings.projects_dir).is_dir(),
            "template_dir_exists": Path(self.settings.template_dir).is_dir(),
            "database_ready": self.settings.db_path.is_file(),
            "checkpoint_database_ready": self.settings.checkpoint_path.parent.is_dir(),
            "diagnostic_id": new_id("doctor"),
        }

    def close(self) -> None:
        self._checkpoint_connection.close()
