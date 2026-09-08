from __future__ import annotations

import argparse
import asyncio
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import httpx

from autoresearch.api import create_api
from autoresearch.application import AutoResearchApplication
from autoresearch.config import Settings

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PROJECT = ROOT / "paper-projects" / "md-metal-ductile-fracture-review"
DEFAULT_EVIDENCE = ROOT / "evidence" / "AR011_REVIEW_BACKEND_LIVE.json"


def _settings(projects_dir: Path) -> Settings:
    return Settings(
        _env_file=ROOT / ".env.local",
        LLM_TIMEOUT_SECONDS=600,
        AUTORESEARCH_DATA_DIR=ROOT / "var",
        AUTORESEARCH_DB_PATH=ROOT / "var" / "ar011-live.sqlite3",
        AUTORESEARCH_CHECKPOINT_PATH=ROOT / "var" / "ar011-live-checkpoints.sqlite3",
        AUTORESEARCH_PROJECTS_DIR=projects_dir,
        AUTORESEARCH_TEMPLATE_DIR=ROOT / "paper-projects" / "_template",
    )


async def run(evidence_path: Path) -> dict[str, object]:
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    project_id = f"review-backend-live-{stamp}"
    projects_dir = ROOT / "var" / "ar011-live-projects"
    project_dir = projects_dir / project_id
    (project_dir / "02_literature").mkdir(parents=True, exist_ok=False)
    (project_dir / "05_writing").mkdir(parents=True, exist_ok=False)
    shutil.copy2(
        SOURCE_PROJECT / "02_literature" / "REVIEW_CORPUS.json",
        project_dir / "02_literature" / "REVIEW_CORPUS.json",
    )
    for name in (
        "MANUSCRIPT_REVIEW.md",
        "MANUSCRIPT_REVIEW_AGENT.md",
        "AGENT_REVIEW_RECEIPT.json",
    ):
        shutil.copy2(SOURCE_PROJECT / "05_writing" / name, project_dir / "05_writing" / name)

    settings = _settings(projects_dir)
    if not settings.llm_configured:
        raise RuntimeError("managed LLM profile is incomplete")
    runtime = AutoResearchApplication(settings)
    try:
        transport = httpx.ASGITransport(app=create_api(runtime))
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://autoresearch.local",
            timeout=650,
        ) as client:
            health = (await client.get("/health")).json()
            response = await client.post(
                "/review-runs",
                json={
                    "project_id": project_id,
                    "mode": "compare_only",
                    "idempotency_key": f"ar011-live-{stamp}",
                },
            )
            response.raise_for_status()
            record = response.json()
            fetched = await client.get(f"/review-runs/{record['review_run_id']}")
            fetched.raise_for_status()
            if record["status"] != "completed":
                raise RuntimeError(
                    f"review backend returned {record['status']}: {record.get('error_message')}"
                )

        comparison_path = project_dir / record["artifacts"]["comparison_json"]
        comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
        editor_receipts = comparison["editor_receipt"]
        if len(editor_receipts) != 2 or any(
            item.get("checkpoint_reused") is True for item in editor_receipts
        ):
            raise RuntimeError("live acceptance did not execute two fresh editor stages")
        summary = {
            "schema_version": 1,
            "tested_at": datetime.now(UTC).isoformat(),
            "status": "pass",
            "boundary": "FastAPI -> AutoResearchApplication -> WriterAgent -> "
            "ReviewWorkflowService -> AgentReviewService -> managed LLM",
            "http": {
                "method": "POST",
                "route": "/review-runs",
                "response_status": response.status_code,
            },
            "review_run": {
                "review_run_id": record["review_run_id"],
                "project_id": project_id,
                "mode": record["mode"],
                "status": record["status"],
                "persisted_get_match": fetched.json() == record,
            },
            "runtime": {
                "agent_count": health["agent_count"],
                "entry_agent": health["scientific_review_backend"]["entry_agent"],
                "execution": health["scientific_review_backend"]["execution"],
            },
            "managed_llm": {
                "provider": editor_receipts[0]["provider"],
                "model": editor_receipts[0]["model"],
                "fresh_editor_stages": len(editor_receipts),
                "raw_prompt_persisted": False,
                "raw_response_persisted": False,
            },
            "artifacts": sorted(record["artifacts"]),
            "limitations": [
                "Live acceptance exercised compare_only to avoid regenerating validated prose.",
                "The synchronous local service does not claim queueing or restart recovery.",
                "Model comparison is not human peer review.",
            ],
        }
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        evidence_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return summary
    finally:
        runtime.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(args.evidence)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
