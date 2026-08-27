from __future__ import annotations

import hashlib
import json
import math
import sys
import threading
from pathlib import Path
from typing import Any

from autoresearch.contracts import (
    ArtifactRef,
    DataClassification,
    EvidenceGrade,
    EvidenceItem,
    EvidenceType,
    ExecutionRecord,
    ExecutionStatus,
    ResearchResultInput,
    RunManifest,
    RunManifestCreate,
    WorkPackage,
    WorkPackageUpdate,
    utc_now,
)
from autoresearch.evidence import EvidenceService
from autoresearch.storage import RecordStore


class ExecutionService:
    """Register source-bound results without pretending to understand their domain."""

    PROFILE = "source_bound_result_v1"
    EXECUTOR_VERSION = "2"

    def __init__(self, store: RecordStore, evidence: EvidenceService, projects_dir: Path):
        self.store = store
        self.evidence = evidence
        self.projects_dir = projects_dir.resolve()
        self._lock = threading.RLock()

    @staticmethod
    def _canonical(value: Any) -> bytes:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
        ).encode("utf-8")

    @classmethod
    def _checksum(cls, value: Any) -> str:
        return "sha256:" + hashlib.sha256(cls._canonical(value)).hexdigest()

    @classmethod
    def input_checksum(cls, input_data: ResearchResultInput) -> str:
        return cls._checksum(input_data.model_dump(mode="json"))

    @classmethod
    def payload_checksum(cls, input_data: ResearchResultInput) -> str:
        return cls._checksum(input_data.payload)

    @staticmethod
    def _validate_payload(value: Any, path: str = "payload") -> None:
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{path} contains a non-finite number")
        if isinstance(value, dict):
            for key, item in value.items():
                if not isinstance(key, str) or not key:
                    raise ValueError(f"{path} keys must be non-empty strings")
                ExecutionService._validate_payload(item, f"{path}.{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                ExecutionService._validate_payload(item, f"{path}[{index}]")
        elif value is not None and not isinstance(value, (str, int, float, bool)):
            raise ValueError(f"{path} contains an unsupported value")

    def _project_dir(self, project_id: str) -> Path:
        project_dir = (self.projects_dir / project_id).resolve()
        if not project_dir.is_relative_to(self.projects_dir) or not project_dir.is_dir():
            raise KeyError(f"unknown project: {project_id}")
        return project_dir

    @staticmethod
    def _write_json(path: Path, value: Any) -> str:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        content = json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n"
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
        return "sha256:" + hashlib.sha256(content.encode("utf-8")).hexdigest()

    def list_work_packages(self, project_id: str) -> list[WorkPackage]:
        return [
            WorkPackage.model_validate(raw)
            for raw in self.store.list("work_package", project_id=project_id)
        ]

    def update_work_package(self, work_package_id: str, update: WorkPackageUpdate) -> WorkPackage:
        raw = self.store.get("work_package", work_package_id)
        if raw is None:
            raise KeyError(work_package_id)
        package = WorkPackage.model_validate(raw)
        valid = [
            item.evidence_id
            for item in self.evidence.resolve(update.evidence_ids)
            if item.valid and item.project_id == package.project_id
        ]
        if update.status == "completed" and not valid:
            raise PermissionError("a completed work package requires valid project evidence")
        revised = package.model_copy(
            update={
                "status": update.status,
                "evidence_ids": list(dict.fromkeys([*package.evidence_ids, *valid])),
                "notes": [*package.notes, *([update.note] if update.note else [])],
            }
        )
        self.store.put(
            "work_package",
            revised.work_package_id,
            revised,
            project_id=revised.project_id,
            partition="projects",
        )
        self.store.append_event(
            "work_package.updated",
            {"work_package_id": revised.work_package_id, "status": revised.status},
            project_id=revised.project_id,
            actor="execution_service",
        )
        return revised

    def create_manifest(self, request: RunManifestCreate) -> RunManifest:
        with self._lock:
            if request.profile != self.PROFILE:
                raise ValueError(f"unregistered execution profile: {request.profile}")
            self._project_dir(request.project_id)
            self._validate_payload(request.input_data.payload)
            if request.work_package_id:
                raw = self.store.get("work_package", request.work_package_id)
                if raw is None:
                    raise KeyError(request.work_package_id)
                if WorkPackage.model_validate(raw).project_id != request.project_id:
                    raise ValueError("work package and manifest project identities differ")
            checksum = self.input_checksum(request.input_data)
            if (
                request.input_data.data_classification == DataClassification.SOURCE_BOUND_RESULT
                and request.input_data.source_checksum != self.payload_checksum(request.input_data)
            ):
                raise ValueError("source_checksum must match the canonical submitted payload")
            scope = f"execution_manifest:{request.project_id}"
            remembered = self.store.get_idempotent(scope, request.idempotency_key)
            if remembered:
                existing = self.get_manifest(str(remembered["manifest_id"]))
                if existing is None:
                    raise RuntimeError("idempotency record references a missing manifest")
                if existing.input_checksum != checksum:
                    raise ValueError("idempotency key was already used with different input")
                return existing
            manifest = RunManifest(
                project_id=request.project_id,
                work_package_id=request.work_package_id,
                research_run_id=request.research_run_id,
                profile=request.profile,
                data_classification=request.input_data.data_classification,
                input_checksum=checksum,
                source_uri=request.input_data.source_uri,
                source_checksum=request.input_data.source_checksum,
                random_seed=request.random_seed,
                parameters=request.parameters,
                environment={
                    "python": (
                        f"{sys.version_info.major}.{sys.version_info.minor}."
                        f"{sys.version_info.micro}"
                    ),
                    "registrar": f"{self.PROFILE}:{self.EXECUTOR_VERSION}",
                },
                idempotency_key=request.idempotency_key,
                validation=[
                    "generic source-bound schema",
                    "finite JSON-compatible payload",
                    "no domain interpretation",
                    "no shell execution",
                ],
            )
            self.store.put(
                "execution_input",
                manifest.manifest_id,
                request.input_data.model_dump(mode="json"),
                project_id=request.project_id,
                partition="execution-private",
            )
            self.store.put(
                "run_manifest",
                manifest.manifest_id,
                manifest,
                project_id=request.project_id,
                partition="execution",
            )
            self.store.remember_idempotent(
                scope, request.idempotency_key, {"manifest_id": manifest.manifest_id}
            )
            path = (
                self._project_dir(request.project_id)
                / "04_execution"
                / "runs"
                / manifest.manifest_id
                / "RUN_MANIFEST.json"
            )
            self._write_json(path, manifest.model_dump(mode="json"))
            return manifest

    def get_manifest(self, manifest_id: str) -> RunManifest | None:
        raw = self.store.get("run_manifest", manifest_id)
        return RunManifest.model_validate(raw) if raw else None

    def bind_manifest(
        self, manifest_id: str, *, work_package_id: str | None, research_run_id: str
    ) -> RunManifest:
        manifest = self.get_manifest(manifest_id)
        if manifest is None:
            raise KeyError(manifest_id)
        if manifest.research_run_id not in {None, research_run_id}:
            raise ValueError("manifest is already bound to a different research run")
        if work_package_id:
            raw = self.store.get("work_package", work_package_id)
            if raw is None:
                raise KeyError(work_package_id)
            if WorkPackage.model_validate(raw).project_id != manifest.project_id:
                raise ValueError("work package and manifest project identities differ")
        bound = manifest.model_copy(
            update={
                "work_package_id": work_package_id or manifest.work_package_id,
                "research_run_id": research_run_id,
            }
        )
        self.store.put(
            "run_manifest",
            bound.manifest_id,
            bound,
            project_id=bound.project_id,
            partition="execution",
        )
        return bound

    def list_manifests(self, project_id: str) -> list[RunManifest]:
        return [
            RunManifest.model_validate(raw)
            for raw in self.store.list("run_manifest", project_id=project_id)
        ]

    def execute(self, manifest_id: str) -> ExecutionRecord:
        with self._lock:
            manifest = self.get_manifest(manifest_id)
            if manifest is None:
                raise KeyError(manifest_id)
            if manifest.status == ExecutionStatus.COMPLETED and manifest.execution_id:
                raw = self.store.get("execution_record", manifest.execution_id)
                if raw is None:
                    raise RuntimeError("completed manifest references a missing record")
                return ExecutionRecord.model_validate(raw)
            raw = self.store.get("execution_input", manifest.manifest_id)
            if raw is None:
                raise RuntimeError("manifest input is missing")
            input_data = ResearchResultInput.model_validate(raw)
            if self.input_checksum(input_data) != manifest.input_checksum:
                raise RuntimeError("manifest input checksum mismatch")
            record = ExecutionRecord(
                manifest_id=manifest.manifest_id,
                project_id=manifest.project_id,
                status=ExecutionStatus.RUNNING,
                actual_execution=False,
            )
            result = {
                "manifest_id": manifest.manifest_id,
                "profile": manifest.profile,
                "schema_name": input_data.schema_name,
                "schema_version": input_data.schema_version,
                "data_classification": input_data.data_classification,
                "input_checksum": manifest.input_checksum,
                "summary": input_data.summary,
                "payload": input_data.payload,
                "interpretation_boundary": (
                    "The core service registered and integrity-checked this payload; it did not "
                    "execute an experiment or infer domain conclusions."
                ),
            }
            relative_uri = (
                f"paper-projects/{manifest.project_id}/04_execution/runs/"
                f"{manifest.manifest_id}/RESULT.json"
            )
            output_path = (
                self._project_dir(manifest.project_id)
                / "04_execution"
                / "runs"
                / manifest.manifest_id
                / "RESULT.json"
            )
            output_checksum = self._write_json(output_path, result)
            artifact = ArtifactRef(
                artifact_id=f"artifact_{record.execution_id}",
                kind="registered_research_result",
                uri=relative_uri,
                checksum=output_checksum,
                summary=(
                    f"schema={input_data.schema_name}:{input_data.schema_version}; "
                    "registration only"
                ),
            )
            grade = (
                EvidenceGrade.E2
                if input_data.data_classification == DataClassification.SOURCE_BOUND_RESULT
                else EvidenceGrade.E1
            )
            evidence = self.evidence.add(
                EvidenceItem(
                    project_id=manifest.project_id,
                    evidence_type=EvidenceType.EXPERIMENT,
                    grade=grade,
                    title="Registered source-bound research result",
                    claim=input_data.summary,
                    source_uri=relative_uri,
                    source_id=record.execution_id,
                    locator="RESULT.json payload and interpretation_boundary",
                    checksum=output_checksum,
                    independent_source=f"registered-result:{record.execution_id}",
                    metadata={
                        "manifest_id": manifest.manifest_id,
                        "schema_name": input_data.schema_name,
                        "actual_execution": False,
                        "semantic_interpretation": False,
                    },
                ),
                actor="execution_service",
            )
            completed = record.model_copy(
                update={
                    "status": ExecutionStatus.COMPLETED,
                    "completed_at": utc_now(),
                    "metrics": {
                        "schema_name": input_data.schema_name,
                        "payload_field_count": len(input_data.payload),
                        "interpretation": "not_performed",
                    },
                    "artifact_refs": [artifact],
                    "evidence_ids": [evidence.evidence_id],
                    "validation": [
                        "payload checksum verified",
                        "domain interpretation not performed",
                    ],
                }
            )
            final_manifest = manifest.model_copy(
                update={
                    "status": ExecutionStatus.COMPLETED,
                    "execution_id": completed.execution_id,
                    "output_artifacts": [artifact],
                    "validation": [*manifest.validation, *completed.validation],
                }
            )
            self.store.put(
                "execution_record",
                completed.execution_id,
                completed,
                project_id=manifest.project_id,
                partition="execution",
            )
            self.store.put(
                "run_manifest",
                manifest.manifest_id,
                final_manifest,
                project_id=manifest.project_id,
                partition="execution",
            )
            return completed

    def get_execution(self, execution_id: str) -> ExecutionRecord | None:
        raw = self.store.get("execution_record", execution_id)
        return ExecutionRecord.model_validate(raw) if raw else None

    def list_executions(self, project_id: str) -> list[ExecutionRecord]:
        return [
            ExecutionRecord.model_validate(raw)
            for raw in self.store.list("execution_record", project_id=project_id)
        ]
