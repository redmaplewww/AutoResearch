from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import httpx

from autoresearch.api import create_api
from autoresearch.application import AutoResearchApplication
from autoresearch.config import Settings

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "ar013-cross-domain-context-smoke"
TOPIC = "软件供应链中的可复现构建证据机制"


def _fixture_sources() -> list[dict[str, object]]:
    abstracts = (
        (
            "Reproducible builds test whether independent build environments can produce "
            "bit-for-bit equivalent artifacts from the same declared source and build inputs. "
            "The evidence is strongest when environments, toolchains, timestamps and dependency "
            "resolution are recorded, while a matching artifact alone does not identify which "
            "undeclared input caused a later mismatch."
        ),
        (
            "Software bills of materials enumerate components and dependency relationships for a "
            "released artifact. They improve inventory and vulnerability triage, but an inventory "
            "does not by itself prove that the listed source and build process produced the exact "
            "binary under review. Composition evidence and build provenance therefore answer "
            "different questions."
        ),
        (
            "Signed provenance statements bind build subjects to declared inputs, builder identity "
            "and process metadata. Their assurance depends on key custody, the isolation of the "
            "builder and verification policy. A valid signature authenticates a statement but does "
            "not independently establish that every material dependency or execution step was "
            "faithfully declared."
        ),
        (
            "Hermetic build systems restrict undeclared network, filesystem and environment inputs "
            "to reduce hidden state. This improves repeatability and narrows causal diagnosis when "
            "outputs diverge. Hermeticity remains a property of the enforced build boundary, and "
            "must be distinguished from source authenticity, dependency trust and the security of "
            "the build service itself."
        ),
        (
            "Transparency logs provide append-only, publicly auditable records for signed software "
            "events. Inclusion and consistency proofs can expose equivocation or omitted history "
            "when monitors participate. Transparency does not assess the truth of the "
            "logged claim, "
            "so it complements rather than replaces provenance validation and independent artifact "
            "reproduction."
        ),
        (
            "Independent rebuilders compare artifacts produced by separate parties and publish "
            "attestations or mismatch reports. Agreement can reduce reliance on one build "
            "operator, whereas disagreement creates a diagnostic task involving source version, "
            "dependencies, toolchain and environment. The evidentiary value depends on "
            "independence, reproducible "
            "procedures and preserved comparison records."
        ),
    )
    themes = (
        ["reproducible builds", "hidden inputs", "artifact equivalence"],
        ["software bill of materials", "composition", "dependency inventory"],
        ["signed provenance", "builder identity", "attestation"],
        ["hermetic builds", "environment isolation", "repeatability"],
        ["transparency log", "inclusion proof", "monitoring"],
        ["independent rebuilders", "verification", "mismatch diagnosis"],
    )
    return [
        {
            "source_id": f"R{index:02d}",
            "title": f"Synthetic acceptance evidence note {index}",
            "authors": ["AutoResearch acceptance fixture"],
            "year": 2026,
            "journal": "Synthetic acceptance corpus",
            "doi": f"10.0000/ar013.fixture.{index}",
            "canonical_url": f"https://example.invalid/ar013/fixture/{index}",
            "evidence_url": f"https://example.invalid/ar013/fixture/{index}",
            "abstract": abstract,
            "evidence_scope": "public_abstract",
            "themes": source_themes,
            "crossref_update_status": "synthetic_acceptance_fixture_not_a_publication",
        }
        for index, (abstract, source_themes) in enumerate(
            zip(abstracts, themes, strict=True), start=1
        )
    ]


async def run() -> dict[str, object]:
    projects_dir = ROOT / "var" / "ar013-cross-domain-projects"
    project_dir = projects_dir / PROJECT_ID
    corpus_path = project_dir / "02_literature" / "REVIEW_CORPUS.json"
    corpus_path.parent.mkdir(parents=True, exist_ok=True)
    corpus = {
        "schema_version": 1,
        "topic": TOPIC,
        "evidence_policy": "synthetic acceptance fixture; not a literature claim",
        "source_count": 6,
        "sources": _fixture_sources(),
    }
    corpus_path.write_text(
        json.dumps(corpus, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    settings = Settings(
        _env_file=ROOT / ".env.local",
        LLM_TIMEOUT_SECONDS=600,
        AUTORESEARCH_PROJECTS_DIR=projects_dir,
        AUTORESEARCH_TEMPLATE_DIR=ROOT / "paper-projects" / "_template",
        AUTORESEARCH_DATA_DIR=ROOT / "var" / "ar013-cross-domain-data",
        AUTORESEARCH_DB_PATH=ROOT / "var" / "ar013-cross-domain.sqlite3",
        AUTORESEARCH_CHECKPOINT_PATH=ROOT / "var" / "ar013-cross-domain-checkpoints.sqlite3",
    )
    runtime = AutoResearchApplication(settings)
    try:
        transport = httpx.ASGITransport(app=create_api(runtime))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/review-runs",
                json={
                    "project_id": PROJECT_ID,
                    "topic": TOPIC,
                    "objective": "梳理不同证据机制的关系、能力边界与组合方式",
                    "language": "zh-CN",
                    "audience": "软件工程与供应链安全科研读者",
                    "writing_constraints": ["不得把签名等同于事实真实性"],
                    "mode": "context_only",
                    "idempotency_key": "ar013-cross-domain-context-live-002",
                },
            )
            payload = response.json()
            if response.status_code != 201 or payload.get("status") != "completed":
                raise RuntimeError(f"cross-domain context HTTP run failed: {payload}")
            fetched = await client.get(f"/review-runs/{payload['review_run_id']}")
            if fetched.status_code != 200 or fetched.json() != payload:
                raise RuntimeError("persisted cross-domain run did not match POST response")
        context_path = project_dir / payload["artifacts"]["context_memory"]
        context = json.loads(context_path.read_text(encoding="utf-8"))
        evidence = {
            "schema_version": 1,
            "acceptance_kind": "real_managed_llm_http_with_synthetic_source_fixture",
            "http_status": response.status_code,
            "review_run_id": payload["review_run_id"],
            "status": payload["status"],
            "topic": context["topic"],
            "model": payload["model"],
            "memory_id": context["memory_id"],
            "concept_count": len(context["concepts"]),
            "comparison_axis_count": len(context["comparison_axes"]),
            "section_count": len(context["section_headings"]),
            "corpus_sha256": hashlib.sha256(corpus_path.read_bytes()).hexdigest(),
            "context_sha256": hashlib.sha256(context_path.read_bytes()).hexdigest(),
            "boundary": (
                "The provider call is real. The six source records are explicit synthetic "
                "acceptance fixtures and are not claimed as published literature."
            ),
        }
        evidence_path = ROOT / "evidence" / "AR013_CROSS_DOMAIN_CONTEXT_LIVE.json"
        evidence_path.write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return evidence
    finally:
        runtime.close()


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), ensure_ascii=False, indent=2))
