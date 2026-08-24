from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from autoresearch.contracts import OpenAccessRecord, OpenAccessStatus, PaperRecord
from autoresearch.evidence import EvidenceService
from autoresearch.full_text_service import MaterializationResult
from autoresearch.knowledge import KnowledgeService
from autoresearch.search_service import PaperSearchService
from autoresearch.storage import RecordStore


@dataclass
class FakeConnector:
    records: list[dict[str, Any]]
    name: str = "offline"

    def search(self, query: str, limit: int) -> list[dict[str, Any]]:
        return self.records[:limit]


@dataclass
class BatchLLM:
    responses: list[dict[str, Any] | Exception]
    available: bool = True
    calls: list[str] = field(default_factory=list)

    def complete_json(self, *, system: str, user: str) -> dict[str, Any]:
        self.calls.append(user)
        response = self.responses[len(self.calls) - 1]
        if isinstance(response, Exception):
            raise response
        return response


@dataclass
class RecordingResolver:
    paper_ids: list[str] = field(default_factory=list)

    def resolve(self, paper: PaperRecord) -> OpenAccessRecord:
        self.paper_ids.append(paper.paper_id)
        return OpenAccessRecord(
            paper_id=paper.paper_id,
            project_id=paper.project_id,
            status=OpenAccessStatus.OPEN_ACCESS,
            fulltext_url="https://example.test/paper.pdf",
        )


@dataclass
class RecordingMaterializer:
    paper_ids: list[str] = field(default_factory=list)

    def materialize(
        self, paper: PaperRecord, oa_record: OpenAccessRecord
    ) -> MaterializationResult:
        self.paper_ids.append(paper.paper_id)
        return MaterializationResult(paper)


def _service(
    tmp_path: Path,
    records: list[dict[str, Any]],
    llm=None,
    open_access=None,
    materializer=None,
):
    store = RecordStore(tmp_path / "records.sqlite3")
    prepared = []
    for index, record in enumerate(records):
        item = dict(record)
        item.setdefault("paper_id", item.get("doi") or f"paper-{index}")
        prepared.append(item)
    return PaperSearchService(
        store,
        EvidenceService(store),
        KnowledgeService(store),
        network_enabled=True,
        connectors=[FakeConnector(prepared)],
        llm=llm,
        open_access=open_access,
        materializer=materializer,
    )


def _paper(title: str, abstract: str = "", doi: str | None = None) -> PaperRecord:
    return PaperRecord(project_id="p1", title=title, abstract=abstract, doi=doi, source="test")


def _batch_scores(titles: list[str], score: int = 3) -> dict[str, Any]:
    return {"scores": [{"paper_id": title, "relevance_score": score} for title in titles]}


def test_all_deduplicated_connector_candidates_reach_batch_screening(tmp_path: Path):
    records = [
        {"title": f"Paper {index}", "doi": f"10/paper-{index}"}
        for index in range(10)
    ]
    llm = BatchLLM(
        [
            _batch_scores([record["doi"] for record in records[:8]], 3),
            _batch_scores([record["doi"] for record in records[8:]], 3),
        ]
    )
    outcome = _service(tmp_path, records, llm).search("p1", ["topic"], per_connector_limit=20)

    assert len(llm.calls) == 2
    assert all('"paper_id"' in call for call in llm.calls)
    assert len(outcome.papers) == 10


def test_scores_three_and_two_are_retained_but_zero_and_one_rejected(tmp_path: Path):
    records = [{"title": f"Score {score}", "doi": f"10/score-{score}"} for score in range(4)]
    llm = BatchLLM([_batch_scores([record["doi"] for record in records], 2)])
    llm.responses[0] = {
        "scores": [
            {"paper_id": "10/score-0", "relevance_score": 0},
            {"paper_id": "10/score-1", "relevance_score": 1},
            {"paper_id": "10/score-2", "relevance_score": 2},
            {"paper_id": "10/score-3", "relevance_score": 3},
        ]
    }
    outcome = _service(tmp_path, records, llm).search("p1", ["topic"], per_connector_limit=20)

    assert {paper.title for paper in outcome.papers} == {"Score 2", "Score 3"}


def test_original_relevance_context_is_used_not_rewritten_queries(tmp_path: Path):
    records = [{"title": "Candidate", "abstract": "topic", "doi": "10/candidate"}]
    llm = BatchLLM([_batch_scores(["10/candidate"], 3)])
    outcome = _service(tmp_path, records, llm).search(
        "p1",
        ["rewritten retrieval terms"],
        relevance_context="Original user research question",
    )

    assert len(outcome.papers) == 1
    assert "Original user research question" in llm.calls[0]
    assert "rewritten retrieval terms" not in llm.calls[0]


def test_dedupe_happens_before_batch_screening(tmp_path: Path):
    records = [
        {"title": "First", "doi": "10/duplicate"},
        {"title": "Second copy", "doi": "10/duplicate"},
        {"title": "Unique", "doi": "10/unique"},
    ]
    llm = BatchLLM([_batch_scores(["10/duplicate", "10/unique"], 3)])
    outcome = _service(tmp_path, records, llm).search("p1", ["topic"], per_connector_limit=20)

    assert len(llm.calls) == 1
    assert '"paper_id": "10/duplicate"' in llm.calls[0]
    assert "Second copy" not in {paper.title for paper in outcome.papers}


def test_batch_validation_failures_retain_that_batch_and_successful_batches_apply(tmp_path: Path):
    records = [{"title": f"Paper {index}", "doi": f"10/paper-{index}"} for index in range(10)]
    invalid = {"scores": [{"paper_id": "10/paper-0", "relevance_score": 3}]}
    successful = _batch_scores([record["doi"] for record in records[8:]], 3)
    llm = BatchLLM([invalid, successful])
    outcome = _service(tmp_path, records, llm).search("p1", ["topic"], per_connector_limit=20)

    titles = {paper.title for paper in outcome.papers}
    assert {"Paper 8", "Paper 9"} <= titles
    assert len(titles) == 10  # failed batch is fail-open, not dropped
    assert [paper.title for paper in outcome.papers[:2]] == ["Paper 8", "Paper 9"]
    assert any("batch 1" in diagnostic for diagnostic in outcome.diagnostics)


def test_batch_validation_rejects_duplicate_unknown_and_invalid_scores():
    requested = ["a", "b"]
    cases = [
        {
            "scores": [
                {"paper_id": "a", "relevance_score": 3},
                {"paper_id": "a", "relevance_score": 2},
            ]
        },
        {
            "scores": [
                {"paper_id": "a", "relevance_score": 3},
                {"paper_id": "c", "relevance_score": 2},
            ]
        },
        {
            "scores": [
                {"paper_id": "a", "relevance_score": "3"},
                {"paper_id": "b", "relevance_score": 2},
            ]
        },
    ]
    for case in cases:
        try:
            PaperSearchService._validate_batch_scores(case, requested)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid batch was accepted")


def test_unavailable_llm_uses_deterministic_lexical_order_without_rejection(tmp_path: Path):
    records = [
        {"title": "Weak", "abstract": "", "doi": "10/weak"},
        {"title": "Topic strong", "abstract": "", "doi": "10/strong"},
    ]
    llm = BatchLLM([], available=False)
    first_service = _service(tmp_path / "one", records, llm)
    first = first_service.search("p1", ["topic"], per_connector_limit=20)
    second = _service(tmp_path / "two", records, llm).search(
        "p1", ["topic"], per_connector_limit=20
    )

    assert [paper.title for paper in first.papers] == ["Topic strong", "Weak"]
    assert [paper.title for paper in first.papers] == [paper.title for paper in second.papers]
    assert any("unavailable" in diagnostic for diagnostic in first.diagnostics)


def test_unavailable_llm_fallback_caps_and_records_deferred_ids(tmp_path: Path):
    records = [
        {
            "title": f"Paper {index}",
            "abstract": "topic" if index % 2 == 0 else "",
            "doi": f"10/paper-{index}",
        }
        for index in range(25)
    ]
    llm = BatchLLM([], available=False)
    service = _service(tmp_path, records, llm)
    outcome = service.search("p1", ["topic"], per_connector_limit=30)

    event = next(
        event["payload"]
        for event in service.store.events("p1")
        if event["event_type"] == "papers.search_completed"
    )
    assert len(outcome.papers) == 20
    assert len(service.store.list("paper", project_id="p1")) == 25
    assert event["reader_workset_paper_ids"] == [paper.paper_id for paper in outcome.papers]
    assert len(event["deferred_paper_ids"]) == 5
    assert set(event["deferred_paper_ids"]).isdisjoint(event["reader_workset_paper_ids"])
    assert llm.calls == []


def test_reader_workset_caps_at_twenty_and_defers_relevant_records(tmp_path: Path):
    records = [{"title": f"Paper {index}", "doi": f"10/paper-{index}"} for index in range(25)]
    llm = BatchLLM(
        [
            _batch_scores([record["doi"] for record in records[i : i + 8]], 3)
            for i in range(0, 25, 8)
        ]
    )
    service = _service(tmp_path, records, llm)
    outcome = service.search("p1", ["topic"], per_connector_limit=30)

    assert len(outcome.papers) == 20
    assert outcome.papers[0].title == "Paper 0"
    assert len(service.store.list("paper", project_id="p1")) == 25
    assert any("deferred" in diagnostic for diagnostic in outcome.diagnostics)
    event = next(
        event["payload"]
        for event in service.store.events("p1")
        if event["event_type"] == "papers.search_completed"
    )
    assert event["reader_workset_paper_ids"] == [paper.paper_id for paper in outcome.papers]
    assert set(event["deferred_paper_ids"]) == {
        paper["paper_id"] for paper in service.store.list("paper", project_id="p1")
        if paper["paper_id"] not in event["reader_workset_paper_ids"]
    }


def test_deferred_candidates_do_not_trigger_oa_or_materialization(tmp_path: Path):
    records = [{"title": f"Paper {index}", "doi": f"10/paper-{index}"} for index in range(25)]
    llm = BatchLLM(
        [
            _batch_scores([record["doi"] for record in records[i : i + 8]], 3)
            for i in range(0, 25, 8)
        ]
    )
    resolver = RecordingResolver()
    materializer = RecordingMaterializer()
    service = _service(
        tmp_path,
        records,
        llm,
        open_access=resolver,
        materializer=materializer,
    )
    outcome = service.search("p1", ["topic"], per_connector_limit=30)

    assert len(outcome.papers) == 20
    assert len(resolver.paper_ids) == 20
    assert resolver.paper_ids == materializer.paper_ids
    event = next(
        event["payload"]
        for event in service.store.events("p1")
        if event["event_type"] == "papers.search_completed"
    )
    persisted_ids = {paper["paper_id"] for paper in service.store.list("paper", project_id="p1")}
    assert len(event["deferred_paper_ids"]) == 5
    assert set(event["deferred_paper_ids"]) == (
        persisted_ids - set(event["reader_workset_paper_ids"])
    )
    assert set(event["deferred_paper_ids"]).isdisjoint(event["reader_workset_paper_ids"])
    assert event["reader_workset_paper_ids"] == resolver.paper_ids


def test_score_three_precedes_score_two_and_seeds_have_priority(tmp_path: Path):
    records = [{"title": "Score two", "doi": "10/two"}, {"title": "Score three", "doi": "10/three"}]
    seed = _paper("Explicit seed", doi="10/seed")
    llm = BatchLLM([_batch_scores(["10/two", "10/three"], 2)])
    llm.responses[0] = {
        "scores": [
            {"paper_id": "10/two", "relevance_score": 2},
            {"paper_id": "10/three", "relevance_score": 3},
        ]
    }
    outcome = _service(tmp_path, records, llm).search(
        "p1", ["topic"], seed_papers=[seed], per_connector_limit=20
    )

    assert [paper.title for paper in outcome.papers] == [
        "Explicit seed",
        "Score three",
        "Score two",
    ]


def test_more_than_twenty_seeds_are_preserved_but_workset_is_bounded(tmp_path: Path):
    seeds = [_paper(f"Seed {index}", doi=f"10/seed-{index}") for index in range(22)]
    service = _service(tmp_path, [], None)
    outcome = service.search("p1", [], seed_papers=seeds)

    assert len(outcome.papers) == 20
    assert len(service.store.list("paper", project_id="p1")) == 22
    assert any("explicit seed papers deferred" in diagnostic for diagnostic in outcome.diagnostics)
