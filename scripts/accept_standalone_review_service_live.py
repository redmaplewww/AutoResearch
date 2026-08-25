from __future__ import annotations

import argparse
import asyncio
import hashlib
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
DEFAULT_EVIDENCE = ROOT / "evidence" / "AR012_STANDALONE_REVIEW_LIVE.json"
PACKAGE_DIST = ROOT / "packages" / "scientific-review-service" / "dist"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _prepare_project(projects_root: Path, project_id: str) -> Path:
    project_dir = projects_root / project_id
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
    return project_dir


async def run(
    *,
    service_url: str,
    projects_root: Path,
    evidence_path: Path,
) -> dict[str, object]:
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    project_id = f"standalone-live-{stamp}"
    project_dir = _prepare_project(projects_root, project_id)
    settings = Settings(
        _env_file=None,
        LLM_PROVIDER="offline",
        AUTORESEARCH_DATA_DIR=ROOT / "var" / "ar012-original-backend",
        AUTORESEARCH_DB_PATH=ROOT / "var" / "ar012-original-backend" / "autoresearch.sqlite3",
        AUTORESEARCH_CHECKPOINT_PATH=(
            ROOT / "var" / "ar012-original-backend" / "checkpoints.sqlite3"
        ),
        AUTORESEARCH_PROJECTS_DIR=ROOT / "paper-projects",
        AUTORESEARCH_TEMPLATE_DIR=ROOT / "paper-projects" / "_template",
        AUTORESEARCH_REVIEW_SERVICE_URL=service_url,
        AUTORESEARCH_REVIEW_SERVICE_TIMEOUT_SECONDS=650,
    )
    runtime = AutoResearchApplication(settings)
    try:
        transport = httpx.ASGITransport(app=create_api(runtime))
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://original-backend.local",
            timeout=660,
        ) as original:
            original_health = (await original.get("/health")).json()
            response = await original.post(
                "/review-runs",
                json={
                    "project_id": project_id,
                    "mode": "compare_only",
                    "idempotency_key": f"ar012-live-{stamp}",
                },
            )
            response.raise_for_status()
            record = response.json()
            fetched = await original.get(f"/review-runs/{record['review_run_id']}")
            fetched.raise_for_status()
        async with httpx.AsyncClient(base_url=service_url, timeout=10) as standalone:
            service_health = (await standalone.get("/health")).json()

        if record["status"] != "completed":
            raise RuntimeError(
                f"standalone review run failed: {record.get('error_type')}: "
                f"{record.get('error_message')}"
            )
        comparison_path = project_dir / record["artifacts"]["comparison_json"]
        comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
        editor_receipts = comparison["editor_receipt"]
        if len(editor_receipts) != 2 or any(
            item.get("checkpoint_reused") is True for item in editor_receipts
        ):
            raise RuntimeError("standalone live acceptance did not execute fresh editor stages")
        wheel = next(PACKAGE_DIST.glob("autoresearch_scientific_review-0.1.0-*.whl"))
        archive = PACKAGE_DIST / "autoresearch-scientific-review-0.1.0.zip"
        summary = {
            "schema_version": 1,
            "tested_at": datetime.now(UTC).isoformat(),
            "status": "pass",
            "boundary": (
                "Original FastAPI -> AutoResearchApplication -> WriterAgent -> "
                "RemoteReviewWorkflowClient -> installed standalone FastAPI -> "
                "ReviewWorkflowService -> managed LLM"
            ),
            "package": {
                "distribution": "autoresearch-scientific-review",
                "version": "0.1.0",
                "wheel": wheel.name,
                "wheel_sha256": _sha256(wheel),
                "zip": archive.name,
                "zip_sha256": _sha256(archive),
                "langgraph_installed": False,
            },
            "http": {
                "original_backend_status": response.status_code,
                "persisted_get_match": fetched.json() == record,
                "standalone_provider_state": service_health["provider"]["state"],
            },
            "runtime": {
                "agent_count": original_health["agent_count"],
                "entry_agent": original_health["scientific_review_backend"]["entry_agent"],
                "backend_mode": original_health["scientific_review_backend"]["mode"],
            },
            "managed_llm": {
                "provider": editor_receipts[0]["provider"],
                "model": editor_receipts[0]["model"],
                "fresh_editor_stages": len(editor_receipts),
                "raw_prompt_persisted": False,
                "raw_response_persisted": False,
            },
            "review_run": {
                "review_run_id": record["review_run_id"],
                "project_id": project_id,
                "mode": record["mode"],
                "status": record["status"],
            },
            "limitations": [
                "Live acceptance used compare_only and did not regenerate validated prose.",
                "The service is synchronous and has no durable worker queue.",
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
    parser.add_argument("--service-url", required=True)
    parser.add_argument("--projects-root", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    args = parser.parse_args()
    print(
        json.dumps(
            asyncio.run(
                run(
                    service_url=args.service_url,
                    projects_root=args.projects_root.resolve(),
                    evidence_path=args.evidence.resolve(),
                )
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
