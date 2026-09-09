from __future__ import annotations

import json
import re
from typing import Any

import httpx
import pytest

from autoresearch.api import create_api
from autoresearch.application import AutoResearchApplication

ANALYSIS_PAYLOAD = {
    "domain_terms": ["evidence gate", "multi-agent reliability"],
    "structure_sections": [
        {
            "name": "question",
            "summary": "Asks how gates affect reliability.",
            "locator": "abstract",
        },
        {
            "name": "method",
            "summary": "Rule checks plus LLM summarization.",
            "locator": "abstract",
        },
        {
            "name": "findings",
            "summary": "Higher reliability than baselines.",
            "locator": "abstract",
        },
    ],
    "implementation_path": [
        {
            "step": 1,
            "action": "Assemble a benchmark of 120 papers",
            "purpose": "Build the evaluation corpus",
            "tools_or_data": "benchmark dataset",
            "locator": "abstract",
        },
        {
            "step": 2,
            "action": "Run deterministic rule checks",
            "purpose": "Enforce evidence gates",
            "tools_or_data": "rule engine",
            "locator": "abstract",
        },
    ],
    "reasoning_path": [
        {
            "claim": "Evidence gates improve reliability",
            "basis": "Comparison against baseline agent pipelines",
            "locator": "abstract",
        }
    ],
    "research_path": [
        {
            "stage": "problem_definition",
            "action": "Define the reliability question",
            "artifact": "research question",
            "locator": "abstract",
        },
        {
            "stage": "method_design",
            "action": "Design the gate rule set",
            "artifact": "gate design",
            "locator": "abstract",
        },
        {
            "stage": "experiment_execution",
            "action": "Evaluate on the benchmark corpus",
            "artifact": "benchmark results",
            "locator": "abstract",
        },
    ],
    "transferable_practices": ["Register every claim with a locator"],
}

BAD_LOCATOR_PAYLOAD = {
    **ANALYSIS_PAYLOAD,
    "research_path": [
        {
            "stage": "problem_definition",
            "action": "Define the question",
            "artifact": "research question",
            "locator": "p.9",
        }
    ],
}


class DomainTestLLM:
    available = True

    @staticmethod
    def complete_json(*, system: str, user: str):
        if "domain path analyser" in system:
            if "Second Paper" in user:
                return BAD_LOCATOR_PAYLOAD
            return ANALYSIS_PAYLOAD
        if "domain practice grouper" in system:
            payload = json.loads(user)["practices"]
            groups: dict[str, dict[str, Any]] = {}
            for item in payload:
                key = re.sub(r"[^a-z0-9]+", " ", item["practice"].lower()).strip()
                group = groups.setdefault(
                    key, {"canonical": item["practice"], "indices": []}
                )
                group["indices"].append(item["pid"])
            return {"groups": list(groups.values())}
        if "domain playbook synthesiser" in system:
            return {
                "domain_summary": "Synthetic domain summary from aggregation.",
                "workflow_rationale": "Deterministic ordering with model guidance.",
                "stage_guidance": {"method_design": "Lock the rule set before evaluation."},
                "caveats": ["Abstract-only analyses limit depth."],
            }
        return None


class UnavailableLLM:
    available = False

    @staticmethod
    def complete_json(*, system: str, user: str):  # pragma: no cover - never called
        raise AssertionError("unavailable llm must not be called")


async def _setup_project(client: httpx.AsyncClient) -> list[str]:
    await client.post(
        "/api/v1/projects",
        headers={"Idempotency-Key": "domain-setup"},
        json={"project_id": "domain-proj", "title": "Domain understanding"},
    )
    paper_ids = []
    for title in (
        "First Paper on Evidence Gates",
        "Second Paper on Agent Systems",
    ):
        response = await client.post(
            "/api/v1/projects/domain-proj/papers",
            json={
                "title": title,
                "abstract": f"{title} studies gate mechanisms with rule checks.",
                "authors": ["Tester"],
                "year": 2024,
            },
        )
        assert response.status_code == 201
        paper_ids.append(response.json()["paper_id"])
    return paper_ids


@pytest.mark.anyio
async def test_domain_analysis_requires_llm_and_fails_closed_per_paper(
    runtime: AutoResearchApplication,
):
    runtime.llm = DomainTestLLM()
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        paper_ids = await _setup_project(client)

        first = await client.post(
            "/api/v1/projects/domain-proj/domain/analyses",
            json={"paper_ids": paper_ids[:1]},
        )
        assert first.status_code == 201

        # Second paper returns an invalid page locator for abstract-only text,
        # so it must fail closed while the first paper still succeeds.
        batch = await client.post(
            "/api/v1/projects/domain-proj/domain/analyses",
            json={"paper_ids": paper_ids},
        )
        assert batch.status_code == 201
        body = batch.json()
        reused = [item for item in body["analyses"] if item["reused"]]
        assert len(reused) == 1
        assert body["failures"][0]["paper_id"] == paper_ids[1]
        assert body["failures"][0]["code"] == "domain_analysis_invalid"

        stored = await client.get("/api/v1/projects/domain-proj/domain/analyses")
        assert stored.status_code == 200
        analyses = stored.json()
        assert len(analyses) == 1
        analysis = analyses[0]
        assert analysis["paper_id"] == paper_ids[0]
        assert analysis["source"] == "abstract"
        assert analysis["structure_sections"][0]["locator"] == "abstract"
        assert [step["step"] for step in analysis["implementation_path"]] == [1, 2]
        assert analysis["research_path"][0]["stage"] == "problem_definition"
        assert analysis["evidence_ids"]


@pytest.mark.anyio
async def test_domain_analysis_unavailable_llm_returns_503(
    runtime: AutoResearchApplication,
):
    runtime.llm = UnavailableLLM()
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        paper_ids = await _setup_project(client)
        response = await client.post(
            "/api/v1/projects/domain-proj/domain/analyses",
            json={"paper_ids": paper_ids[:1]},
        )
        assert response.status_code == 503
        assert response.json()["code"] == "capability_unavailable"


@pytest.mark.anyio
async def test_playbook_solidifies_workflow_and_experience_candidates(
    runtime: AutoResearchApplication,
):
    runtime.llm = DomainTestLLM()
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        paper_ids = await _setup_project(client)

        empty = await client.post("/api/v1/projects/domain-proj/domain/playbook", json={})
        assert empty.status_code == 409
        assert empty.json()["code"] == "no_analyses"

        # Both papers need valid analyses: temporarily make the stub lenient by
        # importing a third paper whose analysis payload is always valid.
        third = await client.post(
            "/api/v1/projects/domain-proj/papers",
            json={
                "title": "Third Paper on Gates",
                "abstract": "Third paper studies gates with rule checks.",
                "year": 2024,
            },
        )
        third_id = third.json()["paper_id"]

        batch = await client.post(
            "/api/v1/projects/domain-proj/domain/analyses",
            json={"paper_ids": [paper_ids[0], third_id]},
        )
        assert batch.status_code == 201
        assert batch.json()["failures"] == []

        playbook = await client.post(
            "/api/v1/projects/domain-proj/domain/playbook",
            headers={"Idempotency-Key": "playbook-1"},
            json={},
        )
        assert playbook.status_code == 201
        body = playbook.json()
        assert body["version"] == 1
        assert body["paper_count"] == 2
        assert body["aggregation"] == "deterministic+llm"
        assert body["workflow_stages"][0]["stage"] == "problem_definition"
        stages = [stage["stage"] for stage in body["workflow_stages"]]
        assert stages == [
            "problem_definition",
            "method_design",
            "experiment_execution",
        ]
        guidance = {
            stage["stage"]: stage["guidance"] for stage in body["workflow_stages"]
        }
        assert guidance["method_design"] == "Lock the rule set before evaluation."

        practices = body["practices"]
        assert practices[0]["practice"] == "Register every claim with a locator"
        assert practices[0]["frequency"] == 2

        candidates = body["experience_candidate_ids"]
        assert len(candidates) == 1
        experience = runtime.store.get("experience", candidates[0])
        assert experience is not None
        assert experience["promoted"] is False
        assert experience["recurrence_count"] == 2
        assert experience["evidence_ids"]

        # Recreating the playbook dedupes experience instead of duplicating it.
        second = await client.post(
            "/api/v1/projects/domain-proj/domain/playbook",
            headers={"Idempotency-Key": "playbook-2"},
            json={},
        )
        assert second.status_code == 201
        assert second.json()["version"] == 2
        report = second.json()["experience_report"]
        assert report[0]["updated"] is True
        assert len(runtime.store.list("experience", project_id="domain-proj")) == 1

        latest = await client.get("/api/v1/projects/domain-proj/domain/playbook")
        assert latest.status_code == 200
        assert latest.json()["version"] == 2


@pytest.mark.anyio
async def test_playbook_works_without_llm_enrichment(
    runtime: AutoResearchApplication,
):
    runtime.llm = DomainTestLLM()
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        paper_ids = await _setup_project(client)
        batch = await client.post(
            "/api/v1/projects/domain-proj/domain/analyses",
            json={"paper_ids": paper_ids[:1]},
        )
        assert batch.status_code == 201

        runtime.llm = UnavailableLLM()
        playbook = await client.post(
            "/api/v1/projects/domain-proj/domain/playbook",
            json={},
        )
        assert playbook.status_code == 201
        body = playbook.json()
        assert body["aggregation"] == "deterministic"
        assert body["domain_summary"].startswith("「领域研发工作流与经验沉淀」基于")
        assert body["workflow_stages"]
        # Single-paper practices never reach the recurrence threshold.
        assert body["experience_candidate_ids"] == []


VARIANT_PAYLOAD = {
    **ANALYSIS_PAYLOAD,
    "transferable_practices": ["Anchor each extracted claim to a page locator"],
}


class RephraseGrouperLLM:
    available = True

    @staticmethod
    def complete_json(*, system: str, user: str):
        if "domain path analyser" in system:
            if "Third Paper" in user:
                return VARIANT_PAYLOAD
            return ANALYSIS_PAYLOAD
        if "domain practice grouper" in system:
            payload = json.loads(user)["practices"]
            return {
                "groups": [
                    {
                        "canonical": "Bind every extracted claim to a locator",
                        "indices": [item["pid"] for item in payload],
                    }
                ]
            }
        if "domain playbook synthesiser" in system:
            return {
                "domain_summary": "Merged rephrased practices.",
                "workflow_rationale": "Deterministic ordering.",
                "stage_guidance": {},
                "caveats": [],
            }
        return None


@pytest.mark.anyio
async def test_llm_grouping_merges_rephrased_practices_into_experience(
    runtime: AutoResearchApplication,
):
    runtime.llm = RephraseGrouperLLM()
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        paper_ids = await _setup_project(client)
        third = await client.post(
            "/api/v1/projects/domain-proj/papers",
            json={
                "title": "Third Paper on Gates",
                "abstract": "Third paper studies gates with rule checks.",
                "year": 2024,
            },
        )
        third_id = third.json()["paper_id"]
        batch = await client.post(
            "/api/v1/projects/domain-proj/domain/analyses",
            json={"paper_ids": [paper_ids[0], third_id]},
        )
        assert batch.status_code == 201
        assert batch.json()["failures"] == []

        playbook = await client.post("/api/v1/projects/domain-proj/domain/playbook", json={})
        assert playbook.status_code == 201
        body = playbook.json()
        assert body["practice_grouping"] == "llm"
        assert body["practices"][0]["practice"] == "Bind every extracted claim to a locator"
        assert body["practices"][0]["frequency"] == 2

        candidates = body["experience_candidate_ids"]
        assert len(candidates) == 1
        experience = runtime.store.get("experience", candidates[0])
        assert experience["recurrence_count"] == 2
        assert experience["promoted"] is False
        assert len(experience["evidence_ids"]) == 2

        # Stage shares stay bounded by the paper count even when one analysis
        # lists the same stage twice.
        for stage in body["workflow_stages"]:
            assert stage["frequency"] <= body["paper_count"]
            assert stage["share"] <= 1.0
