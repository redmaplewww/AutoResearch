from __future__ import annotations

import asyncio

import httpx
from autoresearch.config import Settings
from autoresearch.contracts import (
    ReviewRunMode,
    ReviewRunRecord,
    ReviewRunRequest,
    ReviewRunStatus,
)

from autoresearch_review_service.api import create_api
from autoresearch_review_service.config import ReviewServiceSettings
from autoresearch_review_service.runtime import StandaloneReviewRuntime


class FakeRuntime:
    def __init__(self):
        self.record = ReviewRunRecord(
            project_id="demo",
            mode=ReviewRunMode.GENERATE_AND_COMPARE,
            idempotency_key="standalone-review-001",
            status=ReviewRunStatus.COMPLETED,
            artifacts={"manuscript": "05_writing/MANUSCRIPT_REVIEW_AGENT.md"},
        )

    @staticmethod
    def doctor():
        return {
            "ok": True,
            "service": "autoresearch-scientific-review",
            "version": "0.2.0",
            "provider": {"state": "configured_not_probed"},
        }

    def run(self, request: ReviewRunRequest):
        assert request.project_id == "demo"
        return self.record

    def get(self, review_run_id: str):
        return self.record if review_run_id == self.record.review_run_id else None

    def list(self, project_id: str):
        return [self.record] if project_id == "demo" else []


def test_standalone_http_contract() -> None:
    runtime = FakeRuntime()

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=create_api(runtime))  # type: ignore[arg-type]
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            health = await client.get("/health")
            assert health.status_code == 200
            assert health.json()["provider"]["state"] == "configured_not_probed"
            started = await client.post(
                "/review-runs",
                json={
                    "project_id": "demo",
                    "topic": "Standalone arbitrary-domain review",
                    "idempotency_key": "standalone-review-001",
                },
            )
            assert started.status_code == 201
            run_id = started.json()["review_run_id"]
            assert (await client.get(f"/review-runs/{run_id}")).status_code == 200
            assert (await client.get("/review-runs/missing")).status_code == 404
            listed = await client.get("/projects/demo/review-runs")
            assert len(listed.json()) == 1

    asyncio.run(scenario())


def test_doctor_does_not_claim_provider_health_from_configuration(tmp_path) -> None:
    runtime = StandaloneReviewRuntime(
        ReviewServiceSettings(
            _env_file=None,
            AUTORESEARCH_REVIEW_PROJECTS_DIR=tmp_path / "projects",
            AUTORESEARCH_REVIEW_DB_PATH=tmp_path / "review.sqlite3",
        ),
        llm_settings=Settings(_env_file=None, LLM_PROVIDER="offline"),
    )
    doctor = runtime.doctor()
    assert doctor["provider"]["state"] == "offline"
    assert "llm_api_key" not in str(doctor)
