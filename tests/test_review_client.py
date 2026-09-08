from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from autoresearch.application import AutoResearchApplication
from autoresearch.config import Settings
from autoresearch.contracts import (
    ReviewRunMode,
    ReviewRunRecord,
    ReviewRunRequest,
    ReviewRunStatus,
)
from autoresearch.review_client import RemoteReviewWorkflowClient


def _request() -> ReviewRunRequest:
    return ReviewRunRequest(
        project_id="demo",
        topic="远程客户端跨领域综述",
        idempotency_key="remote-review-001",
    )


def _record() -> ReviewRunRecord:
    return ReviewRunRecord(
        project_id="demo",
        mode=ReviewRunMode.GENERATE_AND_COMPARE,
        idempotency_key="remote-review-001",
        status=ReviewRunStatus.COMPLETED,
        artifacts={"manuscript": "05_writing/MANUSCRIPT_REVIEW_AGENT.md"},
    )


def test_remote_review_client_round_trips_typed_contracts() -> None:
    record = _record()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(201, json=record.model_dump(mode="json"))
        if request.url.path == f"/review-runs/{record.review_run_id}":
            return httpx.Response(200, json=record.model_dump(mode="json"))
        if request.url.path == "/projects/demo/review-runs":
            return httpx.Response(200, json=[record.model_dump(mode="json")])
        raise AssertionError(request.url)

    client = RemoteReviewWorkflowClient(
        "http://review.test",
        transport=httpx.MockTransport(handler),
    )
    assert client.run(_request()) == record
    assert client.get(record.review_run_id) == record
    assert client.list("demo") == [record]


def test_remote_review_client_distinguishes_conflict_timeout_and_bad_contract() -> None:
    conflict = RemoteReviewWorkflowClient(
        "http://review.test",
        transport=httpx.MockTransport(lambda request: httpx.Response(409)),
    )
    with pytest.raises(ValueError, match="conflicting"):
        conflict.run(_request())

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("fixture timeout", request=request)

    timeout = RemoteReviewWorkflowClient(
        "http://review.test",
        transport=httpx.MockTransport(timeout_handler),
    )
    with pytest.raises(RuntimeError, match="outcome unknown"):
        timeout.run(_request())

    malformed = RemoteReviewWorkflowClient(
        "http://review.test",
        transport=httpx.MockTransport(lambda request: httpx.Response(201, json={"status": "ok"})),
    )
    with pytest.raises(ValidationError):
        malformed.run(_request())


def test_remote_health_is_observed_not_inferred_from_configuration() -> None:
    unavailable = RemoteReviewWorkflowClient(
        "http://review.test",
        transport=httpx.MockTransport(
            lambda request: (_ for _ in ()).throw(httpx.ConnectError("down", request=request))
        ),
    )
    assert unavailable.safe_status()["health"] == "unavailable"

    healthy = RemoteReviewWorkflowClient(
        "http://review.test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"version": "0.1.0", "provider": {"state": "healthy"}},
            )
        ),
    )
    assert healthy.safe_status() == {
        "mode": "remote_http",
        "health": "healthy",
        "url_configured": True,
        "service_version": "0.1.0",
    }


def test_application_selects_remote_review_without_adding_an_agent(tmp_path) -> None:
    repository_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        _env_file=None,
        LLM_PROVIDER="offline",
        AUTORESEARCH_DATA_DIR=tmp_path / "var",
        AUTORESEARCH_DB_PATH=tmp_path / "var" / "autoresearch.sqlite3",
        AUTORESEARCH_CHECKPOINT_PATH=tmp_path / "var" / "checkpoints.sqlite3",
        AUTORESEARCH_PROJECTS_DIR=tmp_path / "paper-projects",
        AUTORESEARCH_TEMPLATE_DIR=repository_root / "paper-projects" / "_template",
        AUTORESEARCH_REVIEW_SERVICE_URL="http://review.test",
    )
    runtime = AutoResearchApplication(settings)
    try:
        assert isinstance(runtime.review_workflow, RemoteReviewWorkflowClient)
        assert runtime.writer_agent.review_workflow is runtime.review_workflow
        assert len(runtime.agents) == 5
    finally:
        runtime.close()
