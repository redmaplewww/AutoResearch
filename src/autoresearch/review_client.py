from __future__ import annotations

from typing import Protocol

import httpx

from autoresearch.contracts import ReviewRunRecord, ReviewRunRequest


class ReviewWorkflowBackend(Protocol):
    def run(self, request: ReviewRunRequest, *, actor: str = "writer") -> ReviewRunRecord: ...

    def get(self, review_run_id: str) -> ReviewRunRecord | None: ...

    def list(self, project_id: str) -> list[ReviewRunRecord]: ...

    def safe_status(self) -> dict[str, object]: ...


class RemoteReviewWorkflowClient:
    """Typed synchronous client for the standalone scientific-review service."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 650,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        if not self.base_url:
            raise ValueError("review service URL cannot be empty")
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def _client(self, *, timeout_seconds: float | None = None) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=timeout_seconds or self.timeout_seconds,
            transport=self.transport,
        )

    @staticmethod
    def _raise_for_contract(response: httpx.Response) -> None:
        if response.status_code == 409:
            raise ValueError("remote review service rejected a conflicting request")
        if response.is_error:
            raise RuntimeError(f"remote review service HTTP {response.status_code}")

    def run(
        self,
        request: ReviewRunRequest,
        *,
        actor: str = "writer",
    ) -> ReviewRunRecord:
        del actor  # the remote service owns its audit identity
        try:
            with self._client() as client:
                response = client.post(
                    "/review-runs",
                    json=request.model_dump(mode="json"),
                )
        except httpx.TimeoutException as exc:
            raise RuntimeError("remote review service timed out; outcome unknown") from exc
        except httpx.RequestError as exc:
            raise RuntimeError(
                f"remote review service unavailable: {type(exc).__name__}"
            ) from exc
        self._raise_for_contract(response)
        return ReviewRunRecord.model_validate(response.json())

    def get(self, review_run_id: str) -> ReviewRunRecord | None:
        try:
            with self._client() as client:
                response = client.get(f"/review-runs/{review_run_id}")
        except httpx.RequestError as exc:
            raise RuntimeError(
                f"remote review service unavailable: {type(exc).__name__}"
            ) from exc
        if response.status_code == 404:
            return None
        self._raise_for_contract(response)
        return ReviewRunRecord.model_validate(response.json())

    def list(self, project_id: str) -> list[ReviewRunRecord]:
        try:
            with self._client() as client:
                response = client.get(f"/projects/{project_id}/review-runs")
        except httpx.RequestError as exc:
            raise RuntimeError(
                f"remote review service unavailable: {type(exc).__name__}"
            ) from exc
        self._raise_for_contract(response)
        return [ReviewRunRecord.model_validate(item) for item in response.json()]

    def safe_status(self) -> dict[str, object]:
        try:
            with self._client(timeout_seconds=min(self.timeout_seconds, 5)) as client:
                response = client.get("/health")
            self._raise_for_contract(response)
            payload = response.json()
        except (httpx.RequestError, RuntimeError, ValueError):
            return {
                "mode": "remote_http",
                "health": "unavailable",
                "url_configured": True,
            }
        provider = payload.get("provider", {}) if isinstance(payload, dict) else {}
        return {
            "mode": "remote_http",
            "health": provider.get("state", "unknown"),
            "url_configured": True,
            "service_version": payload.get("version") if isinstance(payload, dict) else None,
        }
