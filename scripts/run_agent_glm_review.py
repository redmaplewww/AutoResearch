from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from autoresearch.agent_review import AgentReviewService, generation_receipt, render_comparison
from autoresearch.config import Settings
from autoresearch.llm import LLMService

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "paper-projects" / "md-metal-ductile-fracture-review"
DEFAULT_CORPUS = PROJECT / "02_literature" / "REVIEW_CORPUS.json"
DEFAULT_BASELINE = PROJECT / "05_writing" / "MANUSCRIPT_REVIEW.md"


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(*, corpus: Path, baseline: Path, compare_only: bool = False) -> dict[str, object]:
    settings = Settings(_env_file=ROOT / ".env.local", LLM_TIMEOUT_SECONDS=600)
    if not settings.llm_configured:
        raise RuntimeError("managed LLM profile is incomplete")
    if (
        settings.llm_provider.lower() not in {"glm", "openai-compatible"}
        or settings.llm_model.lower() != "glm-5.2"
    ):
        raise RuntimeError("this acceptance run requires the managed glm-5.2 profile")
    writing_dir = PROJECT / "05_writing"
    review_dir = PROJECT / "06_review"
    writing_dir.mkdir(parents=True, exist_ok=True)
    review_dir.mkdir(parents=True, exist_ok=True)
    service = AgentReviewService(LLMService(settings))
    started = datetime.now(UTC)

    plan_path = writing_dir / "AGENT_REVIEW_PLAN.json"
    draft_path = writing_dir / "AGENT_REVIEW_DRAFT.md"
    manuscript_path = writing_dir / "MANUSCRIPT_REVIEW_AGENT.md"
    mapping_path = writing_dir / "AGENT_CITATION_MAP.json"
    quality_path = review_dir / "AGENT_REVIEW_QUALITY.json"
    repair_path = review_dir / "AGENT_GROUNDING_REPAIR.json"
    coverage_repair_path = review_dir / "AGENT_COVERAGE_REPAIR.json"
    receipt_path = writing_dir / "AGENT_REVIEW_RECEIPT.json"
    if not compare_only:
        # Generation deliberately has no baseline argument or access path.
        result = service.generate(corpus, checkpoint_dir=writing_dir)
        _write_json(plan_path, result["plan"])
        draft_path.write_text(result["draft"], encoding="utf-8")
        manuscript_path.write_text(result["manuscript"], encoding="utf-8")
        _write_json(mapping_path, result["mapping"])
        _write_json(
            quality_path,
            {"grounding": result["grounding"], "manuscript": result["quality"]},
        )
        if result["grounding_repair"] is not None:
            _write_json(repair_path, result["grounding_repair"])
        if result["coverage_repair"] is not None:
            _write_json(coverage_repair_path, result["coverage_repair"])
        _write_json(
            receipt_path,
            generation_receipt(
                corpus_path=corpus,
                manuscript_path=manuscript_path,
                result=result,
                started=started,
            ),
        )
    elif not manuscript_path.is_file():
        raise FileNotFoundError("compare-only requires an existing validated candidate manuscript")

    # The exact user-designated baseline is opened only after candidate persistence and validation.
    comparison = service.compare(
        candidate_path=manuscript_path,
        baseline_path=baseline,
        checkpoint_dir=review_dir,
    )
    comparison_json = review_dir / "REVIEW_COMPARISON.json"
    comparison_md = review_dir / "REVIEW_COMPARISON.md"
    _write_json(comparison_json, comparison)
    comparison_md.write_text(render_comparison(comparison), encoding="utf-8")
    return {
        "status": "completed",
        "manuscript": str(manuscript_path),
        "comparison": str(comparison_md),
        "receipt": str(receipt_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--compare-only", action="store_true")
    args = parser.parse_args()
    result = run(
        corpus=args.corpus.resolve(),
        baseline=args.baseline.resolve(),
        compare_only=args.compare_only,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
