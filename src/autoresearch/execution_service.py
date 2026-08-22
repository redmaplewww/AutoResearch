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
    MetalDamageAnalysisInput,
    RunManifest,
    RunManifestCreate,
    WorkPackage,
    WorkPackageUpdate,
    utc_now,
)
from autoresearch.evidence import EvidenceService
from autoresearch.storage import RecordStore


class ExecutionService:
    """Registered deterministic research execution with auditable artifact lineage."""

    PROFILE = "metal_ductile_damage_v1"
    EXECUTOR_VERSION = "1"

    def __init__(self, store: RecordStore, evidence: EvidenceService, projects_dir: Path):
        self.store = store
        self.evidence = evidence
        self.projects_dir = projects_dir.resolve()
        self._lock = threading.RLock()

    @staticmethod
    def _canonical(value: Any) -> bytes:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")

    @classmethod
    def _checksum(cls, value: Any) -> str:
        return "sha256:" + hashlib.sha256(cls._canonical(value)).hexdigest()

    @classmethod
    def observation_checksum(cls, input_data: MetalDamageAnalysisInput) -> str:
        observations = [item.model_dump(mode="json") for item in input_data.observations]
        return cls._checksum(observations)

    @classmethod
    def input_checksum(cls, input_data: MetalDamageAnalysisInput) -> str:
        return cls._checksum(input_data.model_dump(mode="json"))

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
        temporary.write_bytes(content.encode("utf-8"))
        temporary.replace(path)
        return "sha256:" + hashlib.sha256(content.encode("utf-8")).hexdigest()

    def list_work_packages(self, project_id: str) -> list[WorkPackage]:
        return [
            WorkPackage.model_validate(raw)
            for raw in self.store.list("work_package", project_id=project_id)
        ]

    def update_work_package(
        self,
        work_package_id: str,
        update: WorkPackageUpdate,
    ) -> WorkPackage:
        raw = self.store.get("work_package", work_package_id)
        if raw is None:
            raise KeyError(work_package_id)
        package = WorkPackage.model_validate(raw)
        valid_evidence = [
            item.evidence_id
            for item in self.evidence.resolve(update.evidence_ids)
            if item.valid and item.project_id == package.project_id
        ]
        if update.status == "completed" and not valid_evidence:
            raise PermissionError(
                "a completed work package requires at least one valid project evidence item"
            )
        revised = package.model_copy(
            update={
                "status": update.status,
                "evidence_ids": list(dict.fromkeys([*package.evidence_ids, *valid_evidence])),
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
            {
                "work_package_id": revised.work_package_id,
                "status": revised.status,
                "evidence_ids": revised.evidence_ids,
            },
            project_id=revised.project_id,
            actor="execution_service",
        )
        return revised

    def create_manifest(self, request: RunManifestCreate) -> RunManifest:
        with self._lock:
            return self._create_manifest(request)

    def _create_manifest(self, request: RunManifestCreate) -> RunManifest:
        if request.profile != self.PROFILE:
            raise ValueError(f"unregistered execution profile: {request.profile}")
        self._project_dir(request.project_id)
        if request.work_package_id:
            package_raw = self.store.get("work_package", request.work_package_id)
            if package_raw is None:
                raise KeyError(request.work_package_id)
            package = WorkPackage.model_validate(package_raw)
            if package.project_id != request.project_id:
                raise ValueError("work package and manifest project identities differ")
        if request.research_run_id:
            research_run = self.store.get("run", request.research_run_id)
            if research_run and research_run.get("project_id") != request.project_id:
                raise ValueError("research run and manifest project identities differ")
        input_checksum = self.input_checksum(request.input_data)
        if (
            request.input_data.data_classification
            == DataClassification.MD_TRAJECTORY_SUMMARY
            and request.input_data.source_checksum != self.observation_checksum(request.input_data)
        ):
            raise ValueError(
                "source_checksum must match the canonical submitted observation sequence"
            )
        scope = f"execution_manifest:{request.project_id}"
        remembered = self.store.get_idempotent(scope, request.idempotency_key)
        if remembered:
            raw = self.store.get("run_manifest", remembered["manifest_id"])
            if raw is None:
                raise RuntimeError("idempotency record references a missing manifest")
            existing = RunManifest.model_validate(raw)
            if existing.input_checksum != input_checksum:
                raise ValueError("idempotency key was already used with different input")
            return existing
        manifest = RunManifest(
            project_id=request.project_id,
            work_package_id=request.work_package_id,
            research_run_id=request.research_run_id,
            profile=request.profile,
            data_classification=request.input_data.data_classification,
            input_checksum=input_checksum,
            source_uri=request.input_data.source_uri,
            source_checksum=request.input_data.source_checksum,
            random_seed=request.random_seed,
            parameters=request.parameters,
            environment={
                "python": (
                    f"{sys.version_info.major}.{sys.version_info.minor}."
                    f"{sys.version_info.micro}"
                ),
                "executor": f"{self.PROFILE}:{self.EXECUTOR_VERSION}",
            },
            idempotency_key=request.idempotency_key,
            validation=["registered profile", "bounded structured input", "no shell execution"],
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
        if not self.store.remember_idempotent(
            scope, request.idempotency_key, {"manifest_id": manifest.manifest_id}
        ):
            remembered = self.store.get_idempotent(scope, request.idempotency_key)
            assert remembered is not None
            raw = self.store.get("run_manifest", remembered["manifest_id"])
            assert raw is not None
            return RunManifest.model_validate(raw)

        manifest_path = (
            self._project_dir(request.project_id)
            / "04_execution"
            / "runs"
            / manifest.manifest_id
            / "RUN_MANIFEST.json"
        )
        self._write_json(manifest_path, manifest.model_dump(mode="json"))
        self.store.append_event(
            "execution.manifest_registered",
            {
                "manifest_id": manifest.manifest_id,
                "profile": manifest.profile,
                "input_checksum": manifest.input_checksum,
                "data_classification": manifest.data_classification,
            },
            project_id=manifest.project_id,
            actor="execution_service",
        )
        return manifest

    def get_manifest(self, manifest_id: str) -> RunManifest | None:
        raw = self.store.get("run_manifest", manifest_id)
        return RunManifest.model_validate(raw) if raw else None

    def bind_manifest(
        self,
        manifest_id: str,
        *,
        work_package_id: str | None,
        research_run_id: str,
    ) -> RunManifest:
        manifest = self.get_manifest(manifest_id)
        if manifest is None:
            raise KeyError(manifest_id)
        if manifest.research_run_id not in {None, research_run_id}:
            raise ValueError("manifest is already bound to a different research run")
        if work_package_id:
            package_raw = self.store.get("work_package", work_package_id)
            if package_raw is None:
                raise KeyError(work_package_id)
            package = WorkPackage.model_validate(package_raw)
            if package.project_id != manifest.project_id:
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
        manifest_path = (
            self._project_dir(bound.project_id)
            / "04_execution"
            / "runs"
            / bound.manifest_id
            / "RUN_MANIFEST.json"
        )
        self._write_json(manifest_path, bound.model_dump(mode="json"))
        return bound

    def list_manifests(self, project_id: str) -> list[RunManifest]:
        return [
            RunManifest.model_validate(raw)
            for raw in self.store.list("run_manifest", project_id=project_id)
        ]

    @staticmethod
    def _linear_slope(points: list[tuple[float, float]]) -> float:
        mean_x = sum(point[0] for point in points) / len(points)
        mean_y = sum(point[1] for point in points) / len(points)
        denominator = sum((point[0] - mean_x) ** 2 for point in points)
        if denominator <= 0:
            raise ValueError("initial strain window cannot estimate elastic slope")
        return sum((x - mean_x) * (y - mean_y) for x, y in points) / denominator

    @staticmethod
    def _validate_input(input_data: MetalDamageAnalysisInput) -> list[str]:
        observations = input_data.observations
        strains = [item.strain for item in observations]
        values = [
            value
            for item in observations
            for value in (
                item.strain,
                item.stress_gpa,
                item.dislocation_density_m2,
                item.void_fraction,
                item.centrosymmetry,
            )
            if value is not None
        ]
        if not all(math.isfinite(value) for value in values):
            raise ValueError("observations must contain only finite numeric values")
        if any(
            current <= previous
            for previous, current in zip(strains, strains[1:], strict=False)
        ):
            raise ValueError("strain must be strictly increasing")
        if strains[-1] - strains[0] <= 1e-8:
            raise ValueError("strain span is too small for damage analysis")
        defect_fields = [
            item.dislocation_density_m2 is not None
            or item.void_fraction is not None
            or item.centrosymmetry is not None
            for item in observations
        ]
        if not any(defect_fields):
            raise ValueError("at least one defect observable is required")
        return [
            "strain is strictly increasing",
            "all submitted values are finite",
            "at least one defect observable is present",
        ]

    def _analyze(self, input_data: MetalDamageAnalysisInput) -> tuple[dict[str, Any], list[str]]:
        validation = self._validate_input(input_data)
        observations = input_data.observations
        initial_count = max(3, min(len(observations), len(observations) // 5 + 1))
        modulus = self._linear_slope(
            [(item.strain, item.stress_gpa) for item in observations[:initial_count]]
        )
        peak_index = max(range(len(observations)), key=lambda index: observations[index].stress_gpa)
        peak = observations[peak_index]
        damage_index = next(
            (
                index
                for index in range(peak_index + 1, len(observations))
                if observations[index].stress_gpa <= 0.95 * peak.stress_gpa
            ),
            None,
        )
        half_stress_index = next(
            (
                index
                for index in range(peak_index + 1, len(observations))
                if observations[index].stress_gpa <= 0.5 * peak.stress_gpa
            ),
            None,
        )

        first = observations[0]
        last = observations[-1]
        indicators: list[str] = []
        if (
            first.dislocation_density_m2 is not None
            and last.dislocation_density_m2 is not None
            and last.dislocation_density_m2 > first.dislocation_density_m2
        ):
            indicators.append("dislocation_activity_increased")
        if (
            first.void_fraction is not None
            and last.void_fraction is not None
            and last.void_fraction - first.void_fraction >= 0.005
        ):
            indicators.append("void_fraction_increased")
        if (
            first.centrosymmetry is not None
            and last.centrosymmetry is not None
            and last.centrosymmetry > first.centrosymmetry
        ):
            indicators.append("lattice_disorder_increased")
        if damage_index is None:
            validation.append("no sustained five-percent post-peak stress loss was observed")
        else:
            validation.append("post-peak stress-loss onset was located")

        metrics: dict[str, Any] = {
            "material": input_data.material,
            "temperature_k": input_data.temperature_k,
            "strain_rate_s": input_data.strain_rate_s,
            "loading_mode": input_data.loading_mode,
            "observation_count": len(observations),
            "elastic_slope_gpa": round(modulus, 8),
            "peak_stress_gpa": round(peak.stress_gpa, 8),
            "peak_stress_strain": round(peak.strain, 8),
            "damage_onset_strain": (
                round(observations[damage_index].strain, 8)
                if damage_index is not None
                else "not_detected"
            ),
            "half_peak_stress_strain": (
                round(observations[half_stress_index].strain, 8)
                if half_stress_index is not None
                else "not_detected"
            ),
            "mechanism_indicators": indicators,
            "interpretation_boundary": (
                "Indicators are temporal correlations in submitted summaries; they do not by "
                "themselves establish a causal damage mechanism."
            ),
        }
        return metrics, validation

    def execute(self, manifest_id: str) -> ExecutionRecord:
        with self._lock:
            return self._execute(manifest_id)

    def _execute(self, manifest_id: str) -> ExecutionRecord:
        manifest = self.get_manifest(manifest_id)
        if manifest is None:
            raise KeyError(manifest_id)
        if manifest.status == ExecutionStatus.COMPLETED and manifest.execution_id:
            raw = self.store.get("execution_record", manifest.execution_id)
            if raw is None:
                raise RuntimeError("completed manifest references a missing execution record")
            return ExecutionRecord.model_validate(raw)
        if manifest.status == ExecutionStatus.RUNNING:
            raise RuntimeError("manifest is already running")

        input_raw = self.store.get("execution_input", manifest.manifest_id)
        if input_raw is None:
            raise RuntimeError("manifest input is missing")
        input_data = MetalDamageAnalysisInput.model_validate(input_raw)
        if self.input_checksum(input_data) != manifest.input_checksum:
            raise RuntimeError("manifest input checksum mismatch")

        record = ExecutionRecord(
            manifest_id=manifest.manifest_id,
            project_id=manifest.project_id,
            status=ExecutionStatus.RUNNING,
        )
        running_manifest = manifest.model_copy(
            update={"status": ExecutionStatus.RUNNING, "execution_id": record.execution_id}
        )
        self.store.put(
            "run_manifest",
            manifest.manifest_id,
            running_manifest,
            project_id=manifest.project_id,
            partition="execution",
        )
        try:
            metrics, validation = self._analyze(input_data)
            result_payload = {
                "manifest_id": manifest.manifest_id,
                "profile": manifest.profile,
                "data_classification": manifest.data_classification,
                "input_checksum": manifest.input_checksum,
                "metrics": metrics,
                "validation": validation,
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
            output_checksum = self._write_json(output_path, result_payload)
            artifact = ArtifactRef(
                artifact_id=f"artifact_{record.execution_id}",
                kind="metal_ductile_damage_result",
                uri=relative_uri,
                checksum=output_checksum,
                summary=(
                    f"profile={manifest.profile}; classification={manifest.data_classification}; "
                    f"observations={len(input_data.observations)}"
                ),
            )
            evidence_grade = (
                EvidenceGrade.E1
                if manifest.data_classification == DataClassification.SYNTHETIC_FIXTURE
                else EvidenceGrade.E2
            )
            result_evidence = self.evidence.add(
                EvidenceItem(
                    project_id=manifest.project_id,
                    evidence_type=EvidenceType.EXPERIMENT,
                    grade=evidence_grade,
                    title="Registered metal ductile-damage post-processing run",
                    claim=(
                        f"The registered post-processing run measured peak stress "
                        f"{metrics['peak_stress_gpa']} GPa at strain "
                        f"{metrics['peak_stress_strain']} and damage-onset strain "
                        f"{metrics['damage_onset_strain']}. The listed mechanism indicators are "
                        "temporal correlations, not standalone causal proof."
                    ),
                    source_uri=relative_uri,
                    source_id=record.execution_id,
                    locator="RESULT.json metrics and validation",
                    checksum=output_checksum,
                    independent_source=f"execution:{record.execution_id}",
                    metadata={
                        "manifest_id": manifest.manifest_id,
                        "data_classification": manifest.data_classification,
                        "input_checksum": manifest.input_checksum,
                        "actual_execution": True,
                    },
                ),
                actor="execution_service",
            )
            completed = record.model_copy(
                update={
                    "status": ExecutionStatus.COMPLETED,
                    "completed_at": utc_now(),
                    "metrics": metrics,
                    "artifact_refs": [artifact],
                    "evidence_ids": [result_evidence.evidence_id],
                    "validation": validation,
                }
            )
            completed_manifest = running_manifest.model_copy(
                update={
                    "status": ExecutionStatus.COMPLETED,
                    "output_artifacts": [artifact],
                    "validation": [*running_manifest.validation, *validation],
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
                completed_manifest,
                project_id=manifest.project_id,
                partition="execution",
            )
            manifest_path = output_path.with_name("RUN_MANIFEST.json")
            self._write_json(manifest_path, completed_manifest.model_dump(mode="json"))
            self.store.append_event(
                "execution.completed",
                {
                    "manifest_id": manifest.manifest_id,
                    "execution_id": completed.execution_id,
                    "input_checksum": manifest.input_checksum,
                    "output_checksum": output_checksum,
                    "evidence_id": result_evidence.evidence_id,
                },
                project_id=manifest.project_id,
                actor="execution_service",
            )
            if manifest.work_package_id:
                self.update_work_package(
                    manifest.work_package_id,
                    WorkPackageUpdate(
                        status="completed",
                        evidence_ids=[result_evidence.evidence_id],
                        note=f"Registered execution {completed.execution_id} completed.",
                    ),
                )
            return completed
        except Exception as exc:
            failed = record.model_copy(
                update={
                    "status": ExecutionStatus.FAILED,
                    "completed_at": utc_now(),
                    "error_type": type(exc).__name__,
                    "error_message": str(exc)[:1000],
                }
            )
            failed_manifest = running_manifest.model_copy(
                update={"status": ExecutionStatus.FAILED, "validation": [str(exc)[:1000]]}
            )
            self.store.put(
                "execution_record",
                failed.execution_id,
                failed,
                project_id=manifest.project_id,
                partition="execution",
            )
            self.store.put(
                "run_manifest",
                manifest.manifest_id,
                failed_manifest,
                project_id=manifest.project_id,
                partition="execution",
            )
            self.store.append_event(
                "execution.failed",
                {
                    "manifest_id": manifest.manifest_id,
                    "execution_id": failed.execution_id,
                    "error_type": failed.error_type,
                },
                project_id=manifest.project_id,
                actor="execution_service",
            )
            return failed

    def get_execution(self, execution_id: str) -> ExecutionRecord | None:
        raw = self.store.get("execution_record", execution_id)
        return ExecutionRecord.model_validate(raw) if raw else None

    def list_executions(self, project_id: str) -> list[ExecutionRecord]:
        return [
            ExecutionRecord.model_validate(raw)
            for raw in self.store.list("execution_record", project_id=project_id)
        ]
