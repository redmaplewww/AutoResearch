from __future__ import annotations

import argparse
import json
from pathlib import Path

from autoresearch.application import AutoResearchApplication
from autoresearch.config import Settings
from autoresearch.contracts import ReviewRunMode, ReviewRunRequest, ReviewRunStatus

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "paper-projects" / "md-metal-ductile-fracture-review"
DEFAULT_CORPUS = PROJECT / "02_literature" / "REVIEW_CORPUS.json"
DEFAULT_BASELINE = PROJECT / "05_writing" / "MANUSCRIPT_REVIEW.md"


def _project_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError as exc:
        raise ValueError(f"review path must stay inside {PROJECT}") from exc


def run(
    *,
    corpus: Path,
    baseline: Path,
    compare_only: bool = False,
    generate_only: bool = False,
    idempotency_key: str = "glm-review-formal-backend-v1",
) -> dict[str, object]:
    settings = Settings(
        _env_file=ROOT / ".env.local",
        LLM_TIMEOUT_SECONDS=600,
        AUTORESEARCH_DATA_DIR=ROOT / "var",
        AUTORESEARCH_DB_PATH=ROOT / "var" / "autoresearch.sqlite3",
        AUTORESEARCH_CHECKPOINT_PATH=ROOT / "var" / "checkpoints.sqlite3",
        AUTORESEARCH_PROJECTS_DIR=ROOT / "paper-projects",
        AUTORESEARCH_TEMPLATE_DIR=ROOT / "paper-projects" / "_template",
    )
    if not settings.llm_configured:
        raise RuntimeError("managed LLM profile is incomplete")
    if (
        settings.llm_provider.lower() not in {"glm", "openai-compatible"}
        or settings.llm_model.lower() != "glm-5.2"
    ):
        raise RuntimeError("this acceptance run requires the managed glm-5.2 profile")

    runtime = AutoResearchApplication(settings)
    try:
        record = runtime.run_scientific_review(
            ReviewRunRequest(
                project_id=PROJECT.name,
                topic="分子动力学中金属韧性断裂",
                objective="形成机制导向、跨文献综合的中文学术综述",
                mode=(
                    ReviewRunMode.COMPARE_ONLY
                    if compare_only
                    else (
                        ReviewRunMode.GENERATE_ONLY
                        if generate_only
                        else ReviewRunMode.GENERATE_AND_COMPARE
                    )
                ),
                corpus_relative_path=_project_relative(corpus),
                baseline_relative_path=_project_relative(baseline),
                idempotency_key=idempotency_key,
            )
        )
        if record.status != ReviewRunStatus.COMPLETED:
            raise RuntimeError(
                f"formal review backend failed: {record.error_type}: {record.error_message}"
            )
        return record.model_dump(mode="json")
    finally:
        runtime.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--compare-only", action="store_true")
    parser.add_argument("--generate-only", action="store_true")
    parser.add_argument("--idempotency-key", default="glm-review-formal-backend-v1")
    args = parser.parse_args()
    result = run(
        corpus=args.corpus,
        baseline=args.baseline,
        compare_only=args.compare_only,
        generate_only=args.generate_only,
        idempotency_key=args.idempotency_key,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
