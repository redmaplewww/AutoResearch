from __future__ import annotations

from autoresearch.contracts import ReviewRunRequest
from fastapi import FastAPI, HTTPException

from autoresearch_review_service.runtime import StandaloneReviewRuntime


def create_api(runtime: StandaloneReviewRuntime | None = None) -> FastAPI:
    service = runtime or StandaloneReviewRuntime()
    app = FastAPI(
        title="AutoResearch Scientific Review Service",
        version="0.1.0",
        description="Standalone evidence-governed scientific review writing service",
    )
    app.state.runtime = service

    @app.get("/health")
    def health():
        return service.doctor()

    @app.post("/review-runs", status_code=201)
    def start_review_run(request: ReviewRunRequest):
        try:
            return service.run(request)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/review-runs/{review_run_id}")
    def get_review_run(review_run_id: str):
        record = service.get(review_run_id)
        if record is None:
            raise HTTPException(status_code=404, detail="review run not found")
        return record

    @app.get("/projects/{project_id}/review-runs")
    def list_review_runs(project_id: str):
        return service.list(project_id)

    return app
