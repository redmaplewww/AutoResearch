from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from autoresearch.agents.orchestrator import OrchestratorAgent
from autoresearch.contracts import PaperRecord, ResearchState
from autoresearch.evidence import EvidenceService
from autoresearch.handoffs import HandoffService
from autoresearch.knowledge import KnowledgeService
from autoresearch.search_service import PaperSearchService
from autoresearch.state_machine import StateMachine
from autoresearch.storage import RecordStore


@dataclass
class FakeLLM:
    response: dict[str, Any] | Exception | None
    available: bool = True
    calls: list[str] = field(default_factory=list)

    def complete_json(self, *, system: str, user: str) -> dict[str, Any] | None:
        self.calls.append(user)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def _agent(tmp_path: Path, llm: FakeLLM) -> OrchestratorAgent:
    store = RecordStore(tmp_path / "records.sqlite3")
    evidence = EvidenceService(store)
    return OrchestratorAgent(store, evidence, HandoffService(store), StateMachine(), llm)


def test_valid_llm_query_rewrite_returns_exactly_three_and_preserves_idea(tmp_path: Path):
    idea = "Evaluate reliable clinical decision support for emergency triage"
    llm = FakeLLM(
        {
            "search_queries": [
                "clinical decision support emergency triage",
                "healthcare decision support diagnostic assistance",
                "emergency triage reliability clinical AI",
            ]
        }
    )
    result = _agent(tmp_path, llm).scope(ResearchState(project_id="demo", idea=idea).model_dump())

    assert result["idea"] == idea
    assert result["search_queries"] == llm.response["search_queries"]
    assert len(result["search_queries"]) == 3
    assert len({query.lower() for query in result["search_queries"]}) == 3


def test_query_rewrite_failures_invalid_and_duplicates_use_fallback(tmp_path: Path):
    idea = "Assess climate risk communication for coastal communities"
    invalid_llm = FakeLLM({"search_queries": ["only one"]})
    duplicate_llm = FakeLLM(
        {
            "search_queries": [
                "climate risk coastal communities",
                "coastal communities climate risk",
                "climate communication coastal communities",
            ]
        }
    )
    failing_llm = FakeLLM(RuntimeError("offline"))

    fallback = _agent(tmp_path / "invalid", invalid_llm)._fallback_queries(idea)
    cases = (("invalid", invalid_llm), ("duplicate", duplicate_llm), ("failure", failing_llm))
    for directory, llm in cases:
        result = _agent(tmp_path / directory, llm).scope(
            ResearchState(project_id="demo", idea=idea).model_dump()
        )
        assert result["search_queries"] == fallback
        assert len(result["search_queries"]) == 3
        assert len({query.lower() for query in result["search_queries"]}) == 3
        assert all("systematic review" not in query for query in result["search_queries"])
        assert all("benchmark evaluation" not in query for query in result["search_queries"])


def test_rewritten_queries_still_drive_lexical_ranking(tmp_path: Path):
    queries = [
        "clinical decision support emergency triage",
        "healthcare diagnostic assistance reliability",
        "emergency triage clinical AI",
    ]
    store = RecordStore(tmp_path / "records.sqlite3")
    service = PaperSearchService(
        store,
        EvidenceService(store),
        KnowledgeService(store),
        network_enabled=False,
    )
    paper = PaperRecord(
        project_id="demo",
        title="Reliable clinical decision support for emergency triage",
        source="test",
    )

    assert service._lexical_score(paper, queries) > 0
