from __future__ import annotations

import json
from typing import Annotated

import typer
import uvicorn
from autoresearch.contracts import ReviewRunMode, ReviewRunRequest

from autoresearch_review_service.api import create_api
from autoresearch_review_service.config import ReviewServiceSettings
from autoresearch_review_service.runtime import StandaloneReviewRuntime

app = typer.Typer(
    name="autoresearch-review-service",
    help="Standalone evidence-governed scientific review writing service.",
    no_args_is_help=True,
)


def _echo(value: object) -> None:
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")  # type: ignore[union-attr]
    typer.echo(json.dumps(value, ensure_ascii=False, indent=2, default=str))


@app.command()
def doctor() -> None:
    """Show safe configuration and provider health without exposing credentials."""
    _echo(StandaloneReviewRuntime().doctor())


@app.command()
def serve(
    host: Annotated[str | None, typer.Option("--host")] = None,
    port: Annotated[int | None, typer.Option("--port", min=1, max=65535)] = None,
) -> None:
    """Start the standalone local HTTP service."""
    settings = ReviewServiceSettings()
    runtime = StandaloneReviewRuntime(settings)
    uvicorn.run(
        create_api(runtime),
        host=host or settings.host,
        port=port or settings.port,
    )


@app.command("run-review")
def run_review(
    project_id: Annotated[str, typer.Argument()],
    idempotency_key: Annotated[str, typer.Option("--idempotency-key")],
    mode: Annotated[ReviewRunMode, typer.Option("--mode")] = (
        ReviewRunMode.GENERATE_AND_COMPARE
    ),
    corpus: Annotated[str, typer.Option("--corpus")] = (
        "02_literature/REVIEW_CORPUS.json"
    ),
    baseline: Annotated[str, typer.Option("--baseline")] = (
        "05_writing/MANUSCRIPT_REVIEW.md"
    ),
) -> None:
    """Run a review workflow against one mounted project directory."""
    runtime = StandaloneReviewRuntime()
    _echo(
        runtime.run(
            ReviewRunRequest(
                project_id=project_id,
                mode=mode,
                corpus_relative_path=corpus,
                baseline_relative_path=baseline,
                idempotency_key=idempotency_key,
            )
        )
    )


@app.command("review-status")
def review_status(review_run_id: Annotated[str, typer.Argument()]) -> None:
    """Read one persisted review run."""
    runtime = StandaloneReviewRuntime()
    record = runtime.get(review_run_id)
    if record is None:
        raise typer.BadParameter(f"unknown review run: {review_run_id}")
    _echo(record)
