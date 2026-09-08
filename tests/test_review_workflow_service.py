from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from autoresearch.agent_review import _delta, document_metrics
from autoresearch.api import create_api
from autoresearch.application import AutoResearchApplication
from autoresearch.cli import app as cli_app
from autoresearch.contracts import (
    ReviewRunMode,
    ReviewRunRequest,
    ReviewRunStatus,
)


def _comparison(candidate_path: Path, baseline_path: Path) -> dict[str, object]:
    candidate = document_metrics(candidate_path.read_text(encoding="utf-8"))
    baseline = document_metrics(baseline_path.read_text(encoding="utf-8"))
    delta = _delta(candidate, baseline)
    return {
        "candidate": {"path": str(candidate_path), "sha256": "candidate"},
        "baseline": {"path": str(baseline_path), "sha256": "baseline"},
        "deterministic_metrics": {
            "candidate": candidate,
            "baseline": baseline,
            "candidate_minus_baseline": delta,
        },
        "model_editor_assessment": {
            "preference": "candidate",
            "overall_reason": "fixture comparison",
            "dimensions": [],
        },
    }


class FakeReviewGenerator:
    def __init__(self, *, fail: bool = False):
        self.fail = fail
        self.generate_calls = 0
        self.compare_calls = 0
        self.checkpoint_dirs: list[Path] = []

    def generate(
        self,
        corpus_path: Path,
        *,
        project_id: str,
        topic: str,
        objective: str,
        language: str,
        audience: str,
        writing_constraints: list[str],
        checkpoint_dir: Path | None = None,
    ):
        self.generate_calls += 1
        if self.fail:
            raise RuntimeError("fixture generation failure")
        assert corpus_path.is_file()
        assert checkpoint_dir is not None
        self.checkpoint_dirs.append(checkpoint_dir)
        return {
            "context_memory": {
                "memory_id": "context_fixture",
                "topic": topic,
                "request_sha256": "0" * 64,
            },
            "request_digest": "0" * 64,
            "plan": {"central_thesis": "fixture"},
            "draft": "# 草稿\n\n测试草稿。",
            "manuscript": "# 候选综述\n\n测试正文[1]。\n\n# 参考文献\n\n1. fixture",
            "mapping": {"R01": 1},
            "grounding": {"status": "pass", "failures": []},
            "quality": {"status": "pass", "failures": []},
            "grounding_repair": None,
            "coverage_repair": None,
            "sources": [object()],
            "receipts": [
                {
                    "stage": "fixture",
                    "provider": "offline-test-double",
                    "model": "glm-offline-test",
                }
            ],
        }

    def compare(
        self,
        *,
        candidate_path: Path,
        baseline_path: Path,
        checkpoint_dir: Path | None = None,
        topic: str = "",
    ):
        self.compare_calls += 1
        assert checkpoint_dir is not None
        return _comparison(candidate_path, baseline_path)


def _prepare_review_project(runtime: AutoResearchApplication, project_id: str) -> Path:
    project_dir = runtime.projects.project_path(project_id)
    (project_dir / "02_literature").mkdir(parents=True, exist_ok=True)
    (project_dir / "05_writing").mkdir(parents=True, exist_ok=True)
    (project_dir / "02_literature" / "REVIEW_CORPUS.json").write_text(
        json.dumps({"sources": []}), encoding="utf-8"
    )
    (project_dir / "05_writing" / "MANUSCRIPT_REVIEW.md").write_text(
        "# 基准综述\n\n基准正文。", encoding="utf-8"
    )
    return project_dir


def _request(project_id: str, key: str = "review-fixture-001") -> ReviewRunRequest:
    return ReviewRunRequest(
        project_id=project_id,
        topic="跨领域证据综合测试",
        idempotency_key=key,
    )


def test_review_run_is_writer_owned_persisted_and_idempotent(
    runtime: AutoResearchApplication, project
) -> None:
    _prepare_review_project(runtime, "demo")
    fake = FakeReviewGenerator()
    runtime.review_workflow.generator = fake  # type: ignore[assignment]

    completed = runtime.run_scientific_review(_request("demo"))
    replayed = runtime.run_scientific_review(_request("demo"))

    assert completed.status == ReviewRunStatus.COMPLETED, completed
    assert replayed.review_run_id == completed.review_run_id
    assert fake.generate_calls == 1
    assert fake.compare_calls == 1
    assert runtime.get_review_run(completed.review_run_id) == completed
    assert runtime.list_review_runs("demo") == [completed]
    assert completed.artifacts["manuscript"] == "05_writing/MANUSCRIPT_REVIEW_AGENT.md"
    events = runtime.store.events("demo")
    review_events = [item for item in events if item["event_type"].startswith("review_run.")]
    assert [item["event_type"] for item in review_events] == [
        "review_run.requested",
        "review_run.started",
        "review_run.completed",
    ]
    assert all(item["actor"] == "writer" for item in review_events)


def test_review_failure_remains_queryable(runtime: AutoResearchApplication, project) -> None:
    _prepare_review_project(runtime, "demo")
    runtime.review_workflow.generator = FakeReviewGenerator(fail=True)  # type: ignore[assignment]
    request = ReviewRunRequest(
        project_id="demo",
        topic="跨领域证据综合测试",
        mode=ReviewRunMode.GENERATE_ONLY,
        idempotency_key="review-failure-001",
    )

    failed = runtime.run_scientific_review(request)

    assert failed.status == ReviewRunStatus.FAILED
    assert failed.error_type == "RuntimeError"
    assert failed.error_message == "fixture generation failure"
    assert runtime.get_review_run(failed.review_run_id) == failed


def test_review_corpus_change_uses_a_new_checkpoint_identity(
    runtime: AutoResearchApplication, project
) -> None:
    project_dir = _prepare_review_project(runtime, "demo")
    fake = FakeReviewGenerator()
    runtime.review_workflow.generator = fake  # type: ignore[assignment]
    first = runtime.run_scientific_review(
        ReviewRunRequest(
            project_id="demo",
            topic="跨领域证据综合测试",
            mode=ReviewRunMode.GENERATE_ONLY,
            idempotency_key="review-corpus-v1",
        )
    )
    (project_dir / "02_literature" / "REVIEW_CORPUS.json").write_text(
        json.dumps({"sources": [], "revision": 2}), encoding="utf-8"
    )
    second = runtime.run_scientific_review(
        ReviewRunRequest(
            project_id="demo",
            topic="跨领域证据综合测试",
            mode=ReviewRunMode.GENERATE_ONLY,
            idempotency_key="review-corpus-v2",
        )
    )

    assert first.status == ReviewRunStatus.COMPLETED
    assert second.status == ReviewRunStatus.COMPLETED
    assert fake.checkpoint_dirs[0] != fake.checkpoint_dirs[1]


def test_review_idempotency_key_cannot_change_the_request(
    runtime: AutoResearchApplication, project
) -> None:
    _prepare_review_project(runtime, "demo")
    runtime.review_workflow.generator = FakeReviewGenerator()  # type: ignore[assignment]
    runtime.run_scientific_review(_request("demo", key="review-conflict-001"))

    with pytest.raises(ValueError, match="different request"):
        runtime.run_scientific_review(
            ReviewRunRequest(
                project_id="demo",
                topic="另一个研究主题",
                mode=ReviewRunMode.GENERATE_ONLY,
                idempotency_key="review-conflict-001",
            )
        )


def test_review_request_rejects_server_path_escape() -> None:
    with pytest.raises(ValidationError, match="project-relative"):
        ReviewRunRequest(
            project_id="demo",
            topic="路径安全测试",
            corpus_relative_path="../secret.txt",
            idempotency_key="review-escape-001",
        )


def test_review_request_requires_topic_and_rejects_unknown_domain_switch() -> None:
    with pytest.raises(ValidationError, match="topic"):
        ReviewRunRequest.model_validate(
            {"project_id": "demo", "idempotency_key": "review-topic-001"}
        )
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ReviewRunRequest.model_validate(
            {
                "project_id": "demo",
                "topic": "一个无需领域切换的新主题",
                "domain_pack": "legacy-switch",
                "idempotency_key": "review-topic-002",
            }
        )
    with pytest.raises(ValidationError, match="project-relative"):
        ReviewRunRequest(
            project_id="demo",
            topic="路径安全测试",
            baseline_relative_path="C:\\secret.txt",
            idempotency_key="review-escape-002",
        )


def test_review_run_uses_real_http_boundary(runtime: AutoResearchApplication, project) -> None:
    _prepare_review_project(runtime, "demo")
    fake = FakeReviewGenerator()
    runtime.review_workflow.generator = fake  # type: ignore[assignment]

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=create_api(runtime))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/review-runs",
                json={
                    "project_id": "demo",
                    "topic": "HTTP 边界跨领域综述",
                    "idempotency_key": "review-http-001",
                },
            )
            assert response.status_code == 201
            payload = response.json()
            assert payload["status"] == "completed", payload
            fetched = await client.get(f"/review-runs/{payload['review_run_id']}")
            assert fetched.status_code == 200
            listed = await client.get("/projects/demo/review-runs")
            assert listed.status_code == 200
            assert payload["review_run_id"] in {item["review_run_id"] for item in listed.json()}
            unrelated = await client.post(
                "/review-runs",
                json={
                    "project_id": "demo",
                    "topic": "软件供应链中的可复现构建证据",
                    "objective": "比较证明机制及其边界",
                    "idempotency_key": "review-http-002",
                },
            )
            assert unrelated.status_code == 201
            assert unrelated.json()["status"] == "completed"

    asyncio.run(scenario())
    assert fake.generate_calls == 2
    assert fake.compare_calls == 2


def test_review_run_uses_supported_cli_boundary(
    runtime: AutoResearchApplication, project, monkeypatch
) -> None:
    _prepare_review_project(runtime, "demo")
    fake = FakeReviewGenerator()
    runtime.review_workflow.generator = fake  # type: ignore[assignment]
    monkeypatch.setattr("autoresearch.cli.AutoResearchApplication", lambda: runtime)

    result = CliRunner().invoke(
        cli_app,
        [
            "run-review",
            "demo",
            "--topic",
            "CLI 跨领域综述",
            "--idempotency-key",
            "review-cli-001",
        ],
    )

    assert result.exit_code == 0
    assert json.loads(result.stdout)["status"] == "completed"
    assert fake.generate_calls == 1
    assert fake.compare_calls == 1
