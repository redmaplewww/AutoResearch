from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import httpx
import pytest

from autoresearch.api import create_api
from autoresearch.application import AutoResearchApplication
from autoresearch.contracts import (
    DataClassification,
    ExecutionStatus,
    MetalDamageAnalysisInput,
    PaperRecord,
    RunManifestCreate,
    RunRequest,
)


def _damage_input(
    *,
    classification: DataClassification = DataClassification.SYNTHETIC_FIXTURE,
    source_checksum: str | None = None,
) -> MetalDamageAnalysisInput:
    stresses = [0.0, 2.1, 4.0, 5.5, 6.2, 5.8, 4.5, 2.8]
    observations = [
        {
            "strain": index * 0.02,
            "stress_gpa": stress,
            "dislocation_density_m2": 1.0e12 * (index + 1),
            "void_fraction": 0.001 * max(0, index - 2),
            "centrosymmetry": 0.2 + index * 0.1,
        }
        for index, stress in enumerate(stresses)
    ]
    return MetalDamageAnalysisInput(
        material="fcc-Ni",
        temperature_k=300,
        strain_rate_s=1.0e8,
        data_classification=classification,
        source_uri=("artifact://md/trajectory-summary.json" if source_checksum else None),
        source_checksum=source_checksum,
        observations=observations,
    )


def _papers(project_id: str, tmp_path: Path) -> list[PaperRecord]:
    paths = []
    for index in range(2):
        path = tmp_path / f"metal-damage-{index}.txt"
        path.write_text(
            "Molecular dynamics tensile loading records stress strain response, dislocation "
            "evolution, void growth, and lattice disorder. The method compares boundary "
            "conditions and reports limitations; the indicators alone do not prove causality.",
            encoding="utf-8",
        )
        paths.append(path)
    return [
        PaperRecord(
            project_id=project_id,
            title=f"Atomistic ductile damage study {index}",
            abstract=(
                "This molecular dynamics study evaluates metallic ductile damage with "
                "traceable stress-strain and defect observations."
            ),
            authors=[f"Researcher {index}"],
            year=2024 + index,
            doi=f"10.1000/md-damage-{index}",
            source="user_seed",
            source_record_id=f"md-seed-{index}",
            full_text_path=str(path),
        )
        for index, path in enumerate(paths)
    ]


def test_domain_profile_materializes_metal_damage_scope(
    runtime: AutoResearchApplication,
    project,
):
    result = runtime.run(
        RunRequest(
            project_id="demo",
            idea="分子动力学中的金属韧性损伤机理分析",
        )
    )
    assert result["status"] == "blocked"
    charter = runtime.store.list("research_charter", project_id="demo")[-1]
    assert charter["domain_profile"] == "metal_ductile_damage_v1"
    assert "void fraction" in charter["variables"]
    packages = runtime.execution.list_work_packages("demo")
    assert [package.title for package in packages] == [
        "WP1 Literature evidence",
        "WP2 MD protocol",
        "WP3 Damage analysis",
        "WP4 Manuscript",
    ]


def test_manifest_execution_is_idempotent_and_preserves_lineage(
    runtime: AutoResearchApplication,
    project,
):
    input_data = _damage_input()
    request = RunManifestCreate(
        project_id="demo",
        input_data=input_data,
        idempotency_key="demo:damage:fixture:001",
    )
    first = runtime.create_run_manifest(request)
    second = runtime.create_run_manifest(request)
    assert second.manifest_id == first.manifest_id
    assert first.input_checksum == runtime.execution.input_checksum(input_data)

    executed = runtime.execute_manifest(first.manifest_id)
    repeated = runtime.execute_manifest(first.manifest_id)
    assert executed.status == ExecutionStatus.COMPLETED
    assert repeated.execution_id == executed.execution_id
    assert executed.metrics["peak_stress_gpa"] == 6.2
    assert executed.metrics["damage_onset_strain"] == 0.1
    assert "void_fraction_increased" in executed.metrics["mechanism_indicators"]
    assert executed.artifact_refs[0].checksum
    assert executed.evidence_ids

    project_dir = Path(runtime.settings.projects_dir) / "demo" / "04_execution" / "runs"
    result_path = project_dir / first.manifest_id / "RESULT.json"
    manifest_path = project_dir / first.manifest_id / "RUN_MANIFEST.json"
    assert result_path.is_file()
    assert manifest_path.is_file()
    stored = json.loads(result_path.read_text(encoding="utf-8"))
    assert stored["input_checksum"] == first.input_checksum
    actual_result_checksum = "sha256:" + hashlib.sha256(result_path.read_bytes()).hexdigest()
    assert executed.artifact_refs[0].checksum == actual_result_checksum
    evidence = runtime.evidence.get(executed.evidence_ids[0])
    assert evidence is not None
    assert evidence.grade == "E1"
    assert evidence.metadata["data_classification"] == "synthetic_fixture"
    changed = input_data.model_copy(update={"temperature_k": 600})
    with pytest.raises(ValueError, match="idempotency key"):
        runtime.create_run_manifest(request.model_copy(update={"input_data": changed}))


def test_invalid_observation_sequence_fails_without_result_evidence(
    runtime: AutoResearchApplication,
    project,
):
    input_data = _damage_input()
    observations = list(input_data.observations)
    observations[3] = observations[3].model_copy(update={"strain": observations[2].strain})
    invalid = input_data.model_copy(update={"observations": observations})
    manifest = runtime.create_run_manifest(
        RunManifestCreate(
            project_id="demo",
            input_data=invalid,
            idempotency_key="demo:damage:invalid:001",
        )
    )
    execution = runtime.execute_manifest(manifest.manifest_id)
    assert execution.status == ExecutionStatus.FAILED
    assert execution.error_type == "ValueError"
    assert execution.evidence_ids == []
    assert runtime.execution.get_manifest(manifest.manifest_id).status == ExecutionStatus.FAILED


def test_real_summary_requires_matching_observation_checksum(
    runtime: AutoResearchApplication,
    project,
):
    provisional = _damage_input(
        classification=DataClassification.MD_TRAJECTORY_SUMMARY,
        source_checksum="sha256:" + "0" * 64,
    )
    checksum = runtime.execution.observation_checksum(provisional)
    input_data = provisional.model_copy(update={"source_checksum": checksum})
    manifest = runtime.create_run_manifest(
        RunManifestCreate(
            project_id="demo",
            input_data=input_data,
            idempotency_key="demo:damage:md-summary:001",
        )
    )
    execution = runtime.execute_manifest(manifest.manifest_id)
    evidence = runtime.evidence.get(execution.evidence_ids[0])
    assert evidence is not None
    assert evidence.grade == "E2"


def test_workflow_executes_fixture_but_keeps_manuscript_blocked(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    result = runtime.run(
        RunRequest(
            project_id="demo",
            idea="分子动力学中的金属韧性损伤机理分析",
            seed_papers=_papers("demo", tmp_path),
            execution_input=_damage_input(),
            execution_idempotency_key="demo:workflow:damage:001",
        )
    )
    state = result["state"]
    assert len(state.get("execution_manifest_ids", [])) == 1, state
    assert len(state["execution_run_ids"]) == 1
    execution = runtime.execution.get_execution(state["execution_run_ids"][0])
    assert execution is not None and execution.status == ExecutionStatus.COMPLETED
    assert result["status"] == "blocked"
    manuscript = runtime.store.get("manuscript", state["manuscript_id"])
    assert any("synthetic_fixture" in gap for gap in manuscript["unresolved_gaps"])

    async def fetch_manuscript():
        transport = httpx.ASGITransport(app=create_api(runtime))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(f"/manuscripts/{state['manuscript_id']}")

    response = asyncio.run(fetch_manuscript())
    assert response.status_code == 200 and response.json()["release_ready"] is False


def test_workflow_consumes_checksum_bound_md_summary(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    provisional = _damage_input(
        classification=DataClassification.MD_TRAJECTORY_SUMMARY,
        source_checksum="sha256:" + "0" * 64,
    )
    checksum = runtime.execution.observation_checksum(provisional)
    real_summary = provisional.model_copy(update={"source_checksum": checksum})
    result = runtime.run(
        RunRequest(
            project_id="demo",
            idea="分子动力学中的金属韧性损伤机理分析",
            seed_papers=_papers("demo", tmp_path),
            execution_input=real_summary,
            execution_idempotency_key="demo:workflow:damage:md-summary:001",
        )
    )
    state = result["state"]
    assert result["status"] == "completed"
    assert state["lifecycle_state"] == "draft_reviewed"
    manuscript = runtime.store.get("manuscript", state["manuscript_id"])
    assert manuscript["unresolved_gaps"] == []
    assert "6.2 GPa" in manuscript["sections"]["Results"]


def test_metal_damage_draft_has_complete_framework_without_fake_results(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    result = runtime.run(
        RunRequest(
            project_id="demo",
            idea="分子动力学中的金属韧性损伤机理分析",
            seed_papers=_papers("demo", tmp_path),
        )
    )
    state = result["state"]
    manuscript = runtime.store.get("manuscript", state["manuscript_id"])

    assert manuscript["release_ready"] is False
    assert manuscript["title"].startswith("基于分子动力学的金属韧性损伤演化分析")
    assert {
        "Research Questions and Hypotheses",
        "Method",
        "Experimental Design",
        "Results",
        "Discussion",
        "Limitations",
        "Conclusion",
    }.issubset(manuscript["sections"])
    assert "峰值之后首次不高于峰值95%" in manuscript["sections"]["Method"]
    assert "当前没有可追溯的真实分子动力学实验结果" in manuscript["sections"]["Results"]
    assert "synthetic fixture" not in manuscript["sections"]["Results"]


def test_execution_http_contract(runtime: AutoResearchApplication, project):
    async def scenario():
        transport = httpx.ASGITransport(app=create_api(runtime))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            payload = {
                "project_id": "demo",
                "input_data": _damage_input().model_dump(mode="json"),
                "idempotency_key": "demo:http:damage:001",
            }
            created = await client.post("/execution/manifests", json=payload)
            assert created.status_code == 201
            manifest_id = created.json()["manifest_id"]
            executed = await client.post(f"/execution/manifests/{manifest_id}/execute")
            assert executed.status_code == 200
            execution_id = executed.json()["execution_id"]
            fetched = await client.get(f"/execution/runs/{execution_id}")
            assert fetched.status_code == 200
            assert fetched.json()["status"] == "completed"
            assert (await client.get("/manuscripts/missing")).status_code == 404

    asyncio.run(scenario())
