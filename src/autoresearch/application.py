from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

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
    ExperienceRecord,
    Manuscript,
    ManuscriptRevisionRequest,
    ProjectCreate,
    ReadingAnswer,
    ResearchState,
    ResumeRequest,
    RunRequest,
    RunStatus,
    UserProfileItem,
    WorkPackage,
    WorkPackageUpdate,
    new_id,
    stable_id,
)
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
from autoresearch.search_service import PaperSearchService
from autoresearch.state_machine import StateMachine
from autoresearch.storage import RecordStore
from autoresearch.writing_service import WritingService


class RunExecutionError(RuntimeError):
    def __init__(self, record: dict[str, Any]):
        self.record = record
        run_id = record.get("run_id", "unknown")
        if record.get("resumable"):
            message = f"research run {run_id} stopped at a resumable checkpoint"
        elif record.get("retry_mode") == "resume":
            message = f"research run {run_id} failed while resuming; retry the human resume"
        else:
            message = f"research run {run_id} failed without a resumable checkpoint"
        super().__init__(message)


class ResumableRunError(RunExecutionError):
    pass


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
        self.projects = ProjectService(
            self.settings.projects_dir,
            self.settings.template_dir,
            self.store,
        )
        self.search = PaperSearchService(
            self.store,
            self.evidence,
            self.knowledge,
            network_enabled=self.settings.network_enabled,
        )
        self.reader = PaperReaderService(
            self.store,
            self.evidence,
            self.knowledge,
            llm=self.llm,
        )
        self.writing = WritingService(
            self.store,
            self.evidence,
            self.settings.projects_dir,
            self.llm,
        )
        self.profile = UserProfileService(self.store, self.knowledge)
        self.experiences = ExperienceService(self.store, self.knowledge)
        self.evolution = EvolutionService(self.store)
        self.execution = ExecutionService(self.store, self.evidence)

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
            "resumable": False,
            "retry_mode": None,
            "resume_request_fingerprint": None,
            "error": None,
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

    @staticmethod
    def _snapshot_reader_progress(snapshot: Any) -> tuple[dict[str, Any], list[str]]:
        reader_keys = {
            "parsed_document_ids",
            "reading_card_ids",
            "reader_cursor",
            "reader_current_paper_id",
            "reader_completed_paper_ids",
            "reader_failed_paper_ids",
            "reader_diagnostic_ids",
            "evidence_ids",
            "diagnostics",
        }
        progress: dict[str, Any] = {}
        errors: list[str] = []
        pending = [snapshot]
        seen: set[int] = set()
        while pending:
            item = pending.pop()
            if id(item) in seen:
                continue
            seen.add(id(item))
            values = getattr(item, "values", None)
            if isinstance(values, dict) and "reader_cursor" in values:
                candidate = {key: values[key] for key in reader_keys if key in values}
                if candidate.get("reader_cursor", -1) >= progress.get("reader_cursor", -1):
                    progress = candidate
            for task in getattr(item, "tasks", ()):
                error = getattr(task, "error", None)
                if error:
                    errors.append(str(error)[:1000])
                nested = getattr(task, "state", None)
                if hasattr(nested, "values"):
                    pending.append(nested)
        return progress, errors

    def _save_failed_run(
        self,
        state: dict[str, Any],
        snapshot: Any,
        exc: Exception,
    ) -> dict[str, Any]:
        progress, task_errors = self._snapshot_reader_progress(snapshot)
        projected_state = {**state, **progress}
        projected_state["run_status"] = RunStatus.FAILED.value
        error_message = f"{type(exc).__name__}: {str(exc)}"[:1000]
        diagnostics = list(
            dict.fromkeys(
                [
                    *projected_state.get("diagnostics", []),
                    f"workflow_checkpoint_error: {error_message}",
                ]
            )
        )[-100:]
        projected_state["diagnostics"] = diagnostics
        resumable = bool(getattr(snapshot, "next", ()))
        record = {
            "run_id": projected_state["run_id"],
            "project_id": projected_state["project_id"],
            "status": RunStatus.FAILED.value,
            "state": projected_state,
            "interrupts": [],
            "resumable": resumable,
            "retry_mode": "continue" if resumable else None,
            "resume_request_fingerprint": None,
            "error": {
                "type": type(exc).__name__,
                "message": str(exc)[:1000],
                "checkpoint_errors": task_errors[-20:],
            },
        }
        self.store.put(
            "run",
            projected_state["run_id"],
            record,
            project_id=projected_state["project_id"],
            partition="runs",
        )
        self.store.append_event(
            "run.failed_at_checkpoint",
            {
                "run_id": projected_state["run_id"],
                "resumable": resumable,
                "error_type": type(exc).__name__,
            },
            project_id=projected_state["project_id"],
            actor="application",
        )
        self.projects.sync_run_projection(record)
        return record

    def _save_resume_failure(
        self,
        existing: dict[str, Any],
        snapshot: Any,
        exc: Exception,
        request: ResumeRequest,
    ) -> dict[str, Any]:
        checkpoint_state = dict(snapshot.values) or existing["state"]
        projected_state = dict(checkpoint_state)
        projected_state["run_status"] = RunStatus.INTERRUPTED.value
        error_message = f"{type(exc).__name__}: {str(exc)}"[:1000]
        projected_state["diagnostics"] = list(
            dict.fromkeys(
                [
                    *projected_state.get("diagnostics", []),
                    f"human_resume_checkpoint_error: {error_message}",
                ]
            )
        )[-100:]
        record = {
            "run_id": projected_state["run_id"],
            "project_id": projected_state["project_id"],
            "status": RunStatus.INTERRUPTED.value,
            "state": projected_state,
            "interrupts": existing.get("interrupts", []),
            "resumable": False,
            "retry_mode": "resume",
            "resume_request_fingerprint": self._resume_request_fingerprint(
                projected_state["run_id"],
                request,
            ),
            "error": {
                "type": type(exc).__name__,
                "message": str(exc)[:1000],
                "checkpoint_errors": [str(getattr(task, "error", ""))[:1000]
                                      for task in snapshot.tasks
                                      if getattr(task, "error", None)],
            },
        }
        self.store.put(
            "run",
            projected_state["run_id"],
            record,
            project_id=projected_state["project_id"],
            partition="runs",
        )
        self.store.append_event(
            "run.human_resume_failed",
            {
                "run_id": projected_state["run_id"],
                "error_type": type(exc).__name__,
            },
            project_id=projected_state["project_id"],
            actor="application",
        )
        self.projects.sync_run_projection(record)
        return record

    @staticmethod
    def _resume_request_fingerprint(run_id: str, request: ResumeRequest) -> str:
        return stable_id(
            "resume_request",
            run_id,
            request.approval,
            request.reviewer,
            request.note,
        )

    def _snapshot(self, run_id: str):
        config = {"configurable": {"thread_id": run_id}}
        return self.graph.get_state(config, subgraphs=True)

    @staticmethod
    def _execution_error(record: dict[str, Any]) -> RunExecutionError:
        if record.get("resumable"):
            return ResumableRunError(record)
        return RunExecutionError(record)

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
        config = {"configurable": {"thread_id": state.run_id}}
        self.store.append_event(
            "run.started",
            {"run_id": state.run_id, "idea": state.idea},
            project_id=state.project_id,
            actor="user",
        )
        initial_state = state.model_dump(mode="json")
        self._save_run(initial_state)
        try:
            with self._graph_lock:
                result = self.graph.invoke(initial_state, config=config, durability="sync")
        except Exception as exc:
            with self._graph_lock:
                snapshot = self._snapshot(state.run_id)
            checkpoint_state = dict(snapshot.values) or initial_state
            record = self._save_failed_run(checkpoint_state, snapshot, exc)
            raise self._execution_error(record) from exc
        interrupts = self._interrupts(result)
        return self._save_run(result, interrupts=interrupts)

    def continue_run(self, run_id: str) -> dict[str, Any]:
        existing = self.get_run(run_id)
        if existing is None:
            raise KeyError(run_id)
        if existing.get("interrupts"):
            raise ValueError("run is waiting for a human interrupt; use resume instead")
        if existing.get("status") != RunStatus.FAILED.value or not existing.get("resumable"):
            raise ValueError("run has no resumable failed checkpoint")
        config = {"configurable": {"thread_id": run_id}}
        with self._graph_lock:
            snapshot = self._snapshot(run_id)
        if not snapshot.next:
            raise ValueError("run checkpoint has no pending graph task")
        try:
            with self._graph_lock:
                result = self.graph.invoke(None, config=config, durability="sync")
        except Exception as exc:
            with self._graph_lock:
                failed_snapshot = self._snapshot(run_id)
            state = dict(failed_snapshot.values) or existing["state"]
            record = self._save_failed_run(state, failed_snapshot, exc)
            raise self._execution_error(record) from exc
        interrupts = self._interrupts(result)
        return self._save_run(result, interrupts=interrupts)

    def resume(self, run_id: str, request: ResumeRequest) -> dict[str, Any]:
        existing = self.get_run(run_id)
        if existing is None:
            raise KeyError(run_id)
        if not existing["interrupts"]:
            raise ValueError("run is not waiting for a human interrupt")
        expected_fingerprint = existing.get("resume_request_fingerprint")
        if existing.get("retry_mode") == "resume" and expected_fingerprint:
            actual_fingerprint = self._resume_request_fingerprint(run_id, request)
            if actual_fingerprint != expected_fingerprint:
                raise ValueError("human resume retry must use the identical approval payload")
        config = {"configurable": {"thread_id": run_id}}
        try:
            with self._graph_lock:
                result = self.graph.invoke(
                    Command(resume=request.model_dump(mode="json")),
                    config=config,
                    durability="sync",
                )
        except Exception as exc:
            with self._graph_lock:
                failed_snapshot = self._snapshot(run_id)
            record = self._save_resume_failure(existing, failed_snapshot, exc, request)
            raise RunExecutionError(record) from exc
        interrupts = self._interrupts(result)
        return self._save_run(result, interrupts=interrupts)

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.store.get("run", run_id)

    def graph_state(self, run_id: str) -> dict[str, Any]:
        with self._graph_lock:
            snapshot = self._snapshot(run_id)
        reader_progress, errors = self._snapshot_reader_progress(snapshot)
        record = self.get_run(run_id) or {}
        return {
            "values": dict(snapshot.values),
            "next": list(snapshot.next),
            "checkpoint": snapshot.config,
            "interrupts": [
                getattr(interrupt_item, "value", str(interrupt_item))
                for task in snapshot.tasks
                for interrupt_item in task.interrupts
            ],
            "reader_progress": reader_progress,
            "errors": errors,
            "resumable": bool(record.get("resumable")),
            "retry_mode": record.get("retry_mode"),
        }

    def add_evidence(self, item: EvidenceItem, *, actor: str = "user") -> EvidenceItem:
        return self.evidence.add(item, actor=actor)

    def record_profile(self, item: UserProfileItem) -> UserProfileItem:
        return self.profile.record(item)

    def record_experience(self, item: ExperienceRecord) -> ExperienceRecord:
        return self.experiences.record(item)

    def update_work_package(self, work_package_id: str, update: WorkPackageUpdate) -> WorkPackage:
        return self.execution.update_work_package(work_package_id, update)

    def revise_manuscript(
        self, manuscript_id: str, request: ManuscriptRevisionRequest
    ) -> Manuscript:
        return self.writer_agent.revise(
            manuscript_id,
            request.instructions,
            mode=request.mode,
        )

    def answer_paper(self, paper_id: str, question: str) -> ReadingAnswer:
        return self.reader.answer_question(paper_id, question)

    def propose_evolution(self, proposal: EvolutionProposal) -> EvolutionProposal:
        return self.evolution.propose(proposal)

    def doctor(self) -> dict[str, Any]:
        return {
            "ok": True,
            "version": "0.1.0",
            "python_profile": "3.12+",
            "agents": [agent_id.value for agent_id in self.agents],
            "agent_count": len(self.agents),
            "settings": self.settings.safe_summary(),
            "projects_dir_exists": Path(self.settings.projects_dir).is_dir(),
            "template_dir_exists": Path(self.settings.template_dir).is_dir(),
            "database_ready": self.settings.db_path.is_file(),
            "checkpoint_database_ready": self.settings.checkpoint_path.parent.is_dir(),
            "diagnostic_id": new_id("doctor"),
        }

    def close(self) -> None:
        self._checkpoint_connection.close()
