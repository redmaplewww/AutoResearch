from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path
from typing import Any

from autoresearch.agent_review import (
    AgentReviewService,
    generation_receipt,
    render_comparison,
)
from autoresearch.contracts import (
    ReviewRunMode,
    ReviewRunRecord,
    ReviewRunRequest,
    ReviewRunStatus,
    utc_now,
)
from autoresearch.project_service import ProjectService
from autoresearch.storage import RecordStore


class ReviewWorkflowService:
    """Durable backend adapter for the Writer Agent's scientific-review workflow."""

    RECORD_KIND = "review_run"
    IDEMPOTENCY_SCOPE = "scientific-review"

    def __init__(
        self,
        store: RecordStore,
        projects: ProjectService,
        generator: AgentReviewService,
    ):
        self.store = store
        self.projects = projects
        self.generator = generator
        self._run_lock = threading.RLock()

    @staticmethod
    def _write_json(path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )

    @staticmethod
    def _write_text(path: Path, value: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value.rstrip() + "\n", encoding="utf-8")

    def _persist(self, record: ReviewRunRecord) -> None:
        self.store.put(
            self.RECORD_KIND,
            record.review_run_id,
            record,
            project_id=record.project_id,
            partition="runs",
        )

    def _event(self, event_type: str, record: ReviewRunRecord, *, actor: str) -> None:
        self.store.append_event(
            event_type,
            {
                "review_run_id": record.review_run_id,
                "mode": record.mode,
                "status": record.status,
                "artifacts": record.artifacts,
                "error_type": record.error_type,
            },
            project_id=record.project_id,
            actor=actor,
        )

    def _resolve_project_file(self, project_dir: Path, relative_path: str) -> Path:
        target = (project_dir / relative_path).resolve()
        if not target.is_relative_to(project_dir):
            raise ValueError("review input path escaped project directory")
        return target

    @staticmethod
    def _relative(project_dir: Path, path: Path) -> str:
        return path.relative_to(project_dir).as_posix()

    def get(self, review_run_id: str) -> ReviewRunRecord | None:
        raw = self.store.get(self.RECORD_KIND, review_run_id)
        return ReviewRunRecord.model_validate(raw) if raw else None

    def list(self, project_id: str) -> list[ReviewRunRecord]:
        return [
            ReviewRunRecord.model_validate(raw)
            for raw in self.store.list(self.RECORD_KIND, project_id=project_id)
        ]

    @staticmethod
    def safe_status() -> dict[str, object]:
        return {
            "mode": "in_process",
            "health": "available",
            "url_configured": False,
        }

    @staticmethod
    def _request_signature(request: ReviewRunRequest) -> dict[str, Any]:
        return {
            "topic": request.topic,
            "objective": request.objective,
            "language": request.language,
            "audience": request.audience,
            "writing_constraints": request.writing_constraints,
            "mode": request.mode.value,
            "corpus_relative_path": request.corpus_relative_path,
            "baseline_relative_path": request.baseline_relative_path,
        }

    def _idempotent_result(self, request: ReviewRunRequest) -> ReviewRunRecord | None:
        scope = f"{self.IDEMPOTENCY_SCOPE}:{request.project_id}"
        remembered = self.store.get_idempotent(scope, request.idempotency_key)
        if not remembered:
            return None
        if remembered.get("request") != self._request_signature(request):
            raise ValueError("review idempotency key was already used for a different request")
        return self.get(str(remembered["review_run_id"]))

    def run(self, request: ReviewRunRequest, *, actor: str = "writer") -> ReviewRunRecord:
        with self._run_lock:
            existing = self._idempotent_result(request)
            if existing is not None:
                return existing

            record = ReviewRunRecord(
                project_id=request.project_id,
                mode=request.mode,
                topic=request.topic,
                objective=request.objective,
                language=request.language,
                audience=request.audience,
                writing_constraints=request.writing_constraints,
                idempotency_key=request.idempotency_key,
            )
            scope = f"{self.IDEMPOTENCY_SCOPE}:{request.project_id}"
            claimed = self.store.remember_idempotent(
                scope,
                request.idempotency_key,
                {
                    "review_run_id": record.review_run_id,
                    "request": self._request_signature(request),
                },
            )
            if not claimed:
                winner = self._idempotent_result(request)
                if winner is None:
                    raise RuntimeError("review idempotency claim exists without a run record")
                return winner

            self._persist(record)
            self._event("review_run.requested", record, actor=actor)
            try:
                record = self._execute(record, request, actor=actor)
            except Exception as exc:  # preserve a queryable terminal record
                record = record.model_copy(
                    update={
                        "status": ReviewRunStatus.FAILED,
                        "completed_at": utc_now(),
                        "error_type": type(exc).__name__,
                        "error_message": str(exc)[:1000],
                    }
                )
                self._persist(record)
                self._event("review_run.failed", record, actor=actor)
            return record

    def _execute(
        self,
        record: ReviewRunRecord,
        request: ReviewRunRequest,
        *,
        actor: str,
    ) -> ReviewRunRecord:
        project_dir = self.projects.project_path(request.project_id)
        if not project_dir.is_dir():
            raise FileNotFoundError(f"project directory not found: {request.project_id}")
        corpus_path = self._resolve_project_file(project_dir, request.corpus_relative_path)
        baseline_path = self._resolve_project_file(project_dir, request.baseline_relative_path)
        if not corpus_path.is_file():
            raise FileNotFoundError(f"review corpus not found: {request.corpus_relative_path}")

        writing_dir = project_dir / "05_writing"
        review_dir = project_dir / "06_review"
        writing_dir.mkdir(parents=True, exist_ok=True)
        review_dir.mkdir(parents=True, exist_ok=True)
        corpus_digest = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
        generation_signature = {
            "project_id": request.project_id,
            "topic": request.topic,
            "objective": request.objective,
            "language": request.language,
            "audience": request.audience,
            "writing_constraints": request.writing_constraints,
            "corpus_relative_path": request.corpus_relative_path,
            "corpus_sha256": corpus_digest,
        }
        signature_json = json.dumps(generation_signature, ensure_ascii=False, sort_keys=True)
        checkpoint_dir = (
            writing_dir
            / "checkpoints"
            / hashlib.sha256(signature_json.encode("utf-8")).hexdigest()[:16]
        )
        pre_digest_signature = dict(generation_signature)
        pre_digest_signature.pop("corpus_sha256")
        pre_digest_checkpoint_dir = (
            writing_dir
            / "checkpoints"
            / hashlib.sha256(
                json.dumps(pre_digest_signature, ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest()[:16]
        )
        legacy_request = request.model_copy(update={"mode": ReviewRunMode.GENERATE_AND_COMPARE})
        legacy_signature = json.dumps(
            self._request_signature(legacy_request), ensure_ascii=False, sort_keys=True
        )
        legacy_checkpoint_dir = (
            writing_dir
            / "checkpoints"
            / hashlib.sha256(legacy_signature.encode("utf-8")).hexdigest()[:16]
        )
        if not checkpoint_dir.exists():
            for compatible_dir in (pre_digest_checkpoint_dir, legacy_checkpoint_dir):
                compatible_context = compatible_dir / "RESEARCH_CONTEXT_MEMORY.json"
                if not compatible_context.is_file():
                    continue
                compatible_memory = json.loads(compatible_context.read_text(encoding="utf-8"))
                if compatible_memory.get("corpus_sha256") == corpus_digest:
                    checkpoint_dir = compatible_dir
                    break
        candidate_path = writing_dir / "MANUSCRIPT_REVIEW_AGENT.md"
        receipt_path = writing_dir / "AGENT_REVIEW_RECEIPT.json"
        artifacts: dict[str, str] = {}
        model: dict[str, Any] = {}
        quality: dict[str, Any] = {}
        started = utc_now()
        record = record.model_copy(
            update={"status": ReviewRunStatus.RUNNING, "started_at": started}
        )
        self._persist(record)
        self._event("review_run.started", record, actor=actor)

        if request.mode == ReviewRunMode.CONTEXT_ONLY:
            result = self.generator.contextualize(
                corpus_path,
                project_id=request.project_id,
                topic=request.topic,
                objective=request.objective,
                language=request.language,
                audience=request.audience,
                writing_constraints=request.writing_constraints,
                checkpoint_dir=checkpoint_dir,
            )
            context_path = project_dir / "01_scope" / "RESEARCH_CONTEXT_MEMORY.json"
            context_receipt_path = project_dir / "01_scope" / "CONTEXT_MEMORY_RECEIPT.json"
            self._write_json(context_path, result["context_memory"])
            self._write_json(
                context_receipt_path,
                {
                    "schema_version": 1,
                    "request_sha256": result["request_digest"],
                    "corpus_sha256": result["context_memory"]["corpus_sha256"],
                    "memory_id": result["context_memory"]["memory_id"],
                    "receipts": result["receipts"],
                    "checkpoint_origin": result["checkpoint_origin"],
                },
            )
            origin = result["checkpoint_origin"]
            live = [item for item in result["receipts"] if item.get("provider")]
            last = live[-1] if live else {}
            model = {
                "provider": last.get("provider") or origin.get("provider"),
                "model": last.get("model") or origin.get("model"),
                "managed_profile": True,
                "checkpoint_reused": bool(origin.get("reused")),
            }
            quality = {
                "context_memory": {
                    "status": "pass",
                    "concept_count": len(result["context_memory"]["concepts"]),
                    "comparison_axis_count": len(result["context_memory"]["comparison_axes"]),
                    "section_count": len(result["context_memory"]["section_headings"]),
                }
            }
            artifacts = {
                "context_memory": self._relative(project_dir, context_path),
                "receipt": self._relative(project_dir, context_receipt_path),
            }
        elif request.mode != ReviewRunMode.COMPARE_ONLY:
            # Baseline is deliberately not passed to generation.
            result = self.generator.generate(
                corpus_path,
                project_id=request.project_id,
                topic=request.topic,
                objective=request.objective,
                language=request.language,
                audience=request.audience,
                writing_constraints=request.writing_constraints,
                checkpoint_dir=checkpoint_dir,
            )
            context_path = project_dir / "01_scope" / "RESEARCH_CONTEXT_MEMORY.json"
            plan_path = writing_dir / "AGENT_REVIEW_PLAN.json"
            draft_path = writing_dir / "AGENT_REVIEW_DRAFT.md"
            mapping_path = writing_dir / "AGENT_CITATION_MAP.json"
            quality_path = review_dir / "AGENT_REVIEW_QUALITY.json"
            self._write_json(plan_path, result["plan"])
            self._write_json(context_path, result["context_memory"])
            self._write_text(draft_path, result["draft"])
            self._write_text(candidate_path, result["manuscript"])
            self._write_json(mapping_path, result["mapping"])
            quality = {
                "grounding": result["grounding"],
                "manuscript": result["quality"],
            }
            self._write_json(quality_path, quality)
            if result["grounding_repair"] is not None:
                repair_path = review_dir / "AGENT_GROUNDING_REPAIR.json"
                self._write_json(repair_path, result["grounding_repair"])
                artifacts["grounding_repair"] = self._relative(project_dir, repair_path)
            if result["coverage_repair"] is not None:
                repair_path = review_dir / "AGENT_COVERAGE_REPAIR.json"
                self._write_json(repair_path, result["coverage_repair"])
                artifacts["coverage_repair"] = self._relative(project_dir, repair_path)
            receipt = generation_receipt(
                corpus_path=corpus_path,
                manuscript_path=candidate_path,
                result=result,
                started=started,
            )
            self._write_json(receipt_path, receipt)
            model = {
                "provider": receipt["llm"]["provider"],
                "model": receipt["llm"]["model"],
                "managed_profile": receipt["llm"]["managed_profile"],
            }
            artifacts.update(
                {
                    "plan": self._relative(project_dir, plan_path),
                    "context_memory": self._relative(project_dir, context_path),
                    "draft": self._relative(project_dir, draft_path),
                    "manuscript": self._relative(project_dir, candidate_path),
                    "citation_map": self._relative(project_dir, mapping_path),
                    "quality": self._relative(project_dir, quality_path),
                    "receipt": self._relative(project_dir, receipt_path),
                }
            )
        elif not candidate_path.is_file():
            raise FileNotFoundError("compare-only requires an existing candidate manuscript")
        else:
            artifacts["manuscript"] = self._relative(project_dir, candidate_path)
            quality_path = review_dir / "AGENT_REVIEW_QUALITY.json"
            if quality_path.is_file():
                quality = json.loads(quality_path.read_text(encoding="utf-8"))
                artifacts["quality"] = self._relative(project_dir, quality_path)
            if receipt_path.is_file():
                artifacts["receipt"] = self._relative(project_dir, receipt_path)

        if request.mode in {
            ReviewRunMode.GENERATE_AND_COMPARE,
            ReviewRunMode.COMPARE_ONLY,
        }:
            if not baseline_path.is_file():
                raise FileNotFoundError(
                    f"review baseline not found: {request.baseline_relative_path}"
                )
            comparison = self.generator.compare(
                candidate_path=candidate_path,
                baseline_path=baseline_path,
                checkpoint_dir=review_dir,
                topic=request.topic,
            )
            comparison_json = review_dir / "REVIEW_COMPARISON.json"
            comparison_md = review_dir / "REVIEW_COMPARISON.md"
            self._write_json(comparison_json, comparison)
            self._write_text(comparison_md, render_comparison(comparison))
            artifacts.update(
                {
                    "comparison_json": self._relative(project_dir, comparison_json),
                    "comparison": self._relative(project_dir, comparison_md),
                }
            )
            live_editor_receipts = [
                item
                for item in comparison.get("editor_receipt", [])
                if isinstance(item, dict) and item.get("provider") and item.get("model")
            ]
            if live_editor_receipts:
                model = {
                    "provider": live_editor_receipts[-1]["provider"],
                    "model": live_editor_receipts[-1]["model"],
                    "managed_profile": True,
                }
            if not model and receipt_path.is_file():
                prior_receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                llm = prior_receipt.get("llm", {})
                model = {
                    key: llm[key] for key in ("provider", "model", "managed_profile") if key in llm
                }

        completed = record.model_copy(
            update={
                "status": ReviewRunStatus.COMPLETED,
                "completed_at": utc_now(),
                "artifacts": artifacts,
                "quality": quality,
                "model": model,
            }
        )
        self._persist(completed)
        self._event("review_run.completed", completed, actor=actor)
        return completed
