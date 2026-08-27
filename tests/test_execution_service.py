from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from autoresearch.contracts import (
    DataClassification,
    ResearchResultInput,
    RunManifestCreate,
)
from autoresearch.execution_service import ExecutionService


def _input(*, source_bound: bool = False) -> ResearchResultInput:
    payload = {"observations": [{"x": 1.0, "label": "measured"}], "unit": "a.u."}
    classification = (
        DataClassification.SOURCE_BOUND_RESULT
        if source_bound
        else DataClassification.SYNTHETIC_FIXTURE
    )
    return ResearchResultInput(
        schema_name="domain-owned-result",
        schema_version="1",
        data_classification=classification,
        source_uri="artifact://external/result.json" if source_bound else None,
        source_checksum=(ExecutionService._checksum(payload) if source_bound else None),
        payload=payload,
        summary="The supplied result payload was registered for downstream review.",
    )


def test_generic_result_contract_forbids_unknown_domain_fields() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ResearchResultInput.model_validate(
            {
                **_input().model_dump(),
                "material": "domain-specific field must remain in payload schema",
            }
        )


def test_source_bound_result_requires_matching_provenance() -> None:
    with pytest.raises(ValidationError, match="requires source_uri"):
        ResearchResultInput(
            schema_name="measurement",
            data_classification=DataClassification.SOURCE_BOUND_RESULT,
            payload={"value": 2},
            summary="Measured value supplied by an external executor.",
        )


def test_registration_does_not_claim_domain_analysis_or_execution(runtime, project) -> None:
    manifest = runtime.create_run_manifest(
        RunManifestCreate(
            project_id="demo",
            input_data=_input(source_bound=True),
            idempotency_key="generic-result-001",
        )
    )
    record = runtime.execute_manifest(manifest.manifest_id)
    assert record.status.value == "completed"
    assert record.actual_execution is False
    assert record.metrics["interpretation"] == "not_performed"
    assert record.artifact_refs[0].kind == "registered_research_result"
    result_path = (
        runtime.projects.project_path("demo")
        / "04_execution"
        / "runs"
        / manifest.manifest_id
        / "RESULT.json"
    )
    result = json.loads(result_path.read_text(encoding="utf-8"))
    assert result["payload"] == _input(source_bound=True).payload
    assert (
        "did not execute an experiment or infer domain conclusions"
        in result["interpretation_boundary"]
    )


def test_manifest_idempotency_binds_to_complete_generic_input(runtime, project) -> None:
    request = RunManifestCreate(
        project_id="demo",
        input_data=_input(),
        idempotency_key="generic-result-002",
    )
    first = runtime.create_run_manifest(request)
    second = runtime.create_run_manifest(request)
    assert first.manifest_id == second.manifest_id
    changed = _input().model_copy(update={"summary": "A different summary changes identity."})
    with pytest.raises(ValueError, match="different input"):
        runtime.create_run_manifest(request.model_copy(update={"input_data": changed}))


def test_non_finite_nested_payload_fails_closed(runtime, project) -> None:
    invalid = _input().model_copy(update={"payload": {"value": float("nan")}})
    with pytest.raises(ValueError, match="non-finite"):
        runtime.create_run_manifest(
            RunManifestCreate(
                project_id="demo",
                input_data=invalid,
                idempotency_key="generic-result-003",
            )
        )
