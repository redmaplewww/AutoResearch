from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from autoresearch.contracts import (
    OpenAccessStatus,
    PaperRecord,
)
from autoresearch.evidence import EvidenceService
from autoresearch.knowledge import KnowledgeService
from autoresearch.open_access_service import (
    OPEN_ACCESS_RECORD_KIND,
    OpenAccessLookupResult,
    OpenAccessResolver,
)
from autoresearch.search_service import PaperSearchService
from autoresearch.storage import RecordStore


@dataclass
class FakeProvider:
    name: str
    result: OpenAccessLookupResult | None = None
    error: Exception | None = None
    calls: int = 0
    received_paper_ids: list[str] = field(default_factory=list)

    def lookup(self, paper: PaperRecord) -> OpenAccessLookupResult:
        self.calls += 1
        self.received_paper_ids.append(paper.paper_id)
        if self.error is not None:
            raise self.error
        return self.result or OpenAccessLookupResult()


@dataclass
class FakeSearchConnector:
    name: str
    records: list[dict[str, Any]]

    def search(self, query: str, limit: int) -> list[dict[str, Any]]:
        return self.records[:limit]


@dataclass
class RecordingResolver:
    store: RecordStore
    paper_ids: list[str] = field(default_factory=list)
    persisted_at_call: list[bool] = field(default_factory=list)

    def resolve(self, paper: PaperRecord) -> None:
        self.paper_ids.append(paper.paper_id)
        self.persisted_at_call.append(
            self.store.get("paper", paper.paper_id) is not None
        )


def _paper() -> PaperRecord:
    return PaperRecord(
        paper_id="paper_1",
        project_id="project_1",
        title="Offline OA test paper",
        doi="10.1234/offline-oa-test",
        source="test",
    )


def _resolver(tmp_path: Path, providers: list[FakeProvider]) -> OpenAccessResolver:
    return OpenAccessResolver(RecordStore(tmp_path / "records.sqlite3"), providers)


def test_first_provider_finds_oa(tmp_path: Path):
    first = FakeProvider(
        "unpaywall",
        OpenAccessLookupResult(
            fulltext_url="https://repository.example/paper.pdf",
            license="cc-by",
            diagnostics=["matched repository full text"],
        ),
    )
    second = FakeProvider("openalex", OpenAccessLookupResult())
    resolver = _resolver(tmp_path, [first, second])

    record = resolver.resolve(_paper())

    assert record.status is OpenAccessStatus.OPEN_ACCESS
    assert record.fulltext_url == "https://repository.example/paper.pdf"
    assert record.license == "cc-by"
    assert record.source == "unpaywall"
    assert record.checked_sources == ["unpaywall"]
    assert record.diagnostics == ["matched repository full text"]
    assert first.calls == 1
    assert second.calls == 0


def test_first_provider_misses_and_second_provider_finds_oa(tmp_path: Path):
    first = FakeProvider("unpaywall", OpenAccessLookupResult())
    second = FakeProvider(
        "openalex",
        OpenAccessLookupResult(fulltext_url="https://openalex.example/paper.pdf"),
    )
    resolver = _resolver(tmp_path, [first, second])

    record = resolver.resolve(_paper())

    assert record.status is OpenAccessStatus.OPEN_ACCESS
    assert record.fulltext_url == "https://openalex.example/paper.pdf"
    assert record.source == "openalex"
    assert record.checked_sources == ["unpaywall", "openalex"]


def test_all_providers_successfully_miss(tmp_path: Path):
    first = FakeProvider("unpaywall", OpenAccessLookupResult())
    second = FakeProvider("openalex", OpenAccessLookupResult())
    resolver = _resolver(tmp_path, [first, second])

    record = resolver.resolve(_paper())

    assert record.status is OpenAccessStatus.NO_OPEN_FULLTEXT_FOUND
    assert record.fulltext_url is None
    assert record.checked_sources == ["unpaywall", "openalex"]
    assert record.diagnostics == []


def test_provider_failure_returns_unknown(tmp_path: Path):
    first = FakeProvider("unpaywall", error=TimeoutError())
    second = FakeProvider("openalex", error=ConnectionError())
    resolver = _resolver(tmp_path, [first, second])

    record = resolver.resolve(_paper())

    assert record.status is OpenAccessStatus.UNKNOWN
    assert record.checked_sources == ["unpaywall", "openalex"]
    assert record.diagnostics == [
        "unpaywall failed: TimeoutError",
        "openalex failed: ConnectionError",
    ]


def test_repeated_resolution_updates_one_current_record(tmp_path: Path):
    provider = FakeProvider(
        "unpaywall",
        OpenAccessLookupResult(fulltext_url="https://repository.example/first.pdf"),
    )
    resolver = _resolver(tmp_path, [provider])
    paper = _paper()

    first = resolver.resolve(paper)
    provider.result = OpenAccessLookupResult(
        fulltext_url="https://repository.example/second.pdf",
        license="cc-by-nc",
    )
    second = resolver.resolve(paper)

    stored = resolver.store.get(OPEN_ACCESS_RECORD_KIND, paper.paper_id)
    current_records = resolver.store.list(
        OPEN_ACCESS_RECORD_KIND,
        project_id=paper.project_id,
    )
    assert first.fulltext_url == "https://repository.example/first.pdf"
    assert second.fulltext_url == "https://repository.example/second.pdf"
    assert stored is not None
    assert stored["fulltext_url"] == "https://repository.example/second.pdf"
    assert len(current_records) == 1


def test_paper_without_doi_returns_unknown_without_calling_provider(tmp_path: Path):
    provider = FakeProvider(
        "unpaywall",
        OpenAccessLookupResult(fulltext_url="https://repository.example/paper.pdf"),
    )
    resolver = _resolver(tmp_path, [provider])
    paper = _paper().model_copy(update={"doi": None})

    record = resolver.resolve(paper)

    assert record.status is OpenAccessStatus.UNKNOWN
    assert record.checked_sources == []
    assert any("OA lookup skipped" in diagnostic and "no DOI" in diagnostic
               for diagnostic in record.diagnostics)
    assert provider.calls == 0


def test_search_resolves_deduplicated_persisted_paper_only_when_configured(
    tmp_path: Path,
):
    records = [
        {
            "title": "Deduplicated OA paper",
            "abstract": "Offline abstract",
            "doi": "10.1234/integration-oa",
            "url": "https://example.invalid/paper",
            "source_record_id": "first",
        },
        {
            "title": "Duplicate OA paper",
            "abstract": "Duplicate abstract",
            "doi": "10.1234/integration-oa",
            "url": "https://example.invalid/duplicate",
            "source_record_id": "second",
        },
    ]
    store = RecordStore(tmp_path / "configured.sqlite3")
    resolver = RecordingResolver(store)
    service = PaperSearchService(
        store,
        EvidenceService(store),
        KnowledgeService(store),
        network_enabled=True,
        connectors=[FakeSearchConnector("offline", records)],
        open_access=resolver,
    )

    outcome = service.search("project_1", ["offline"])

    assert len(outcome.papers) == 1
    paper = outcome.papers[0]
    assert resolver.paper_ids == [paper.paper_id]
    assert resolver.persisted_at_call == [True]
    assert store.get("paper", paper.paper_id) is not None

    disabled_store = RecordStore(tmp_path / "disabled.sqlite3")
    disabled_resolver = RecordingResolver(disabled_store)
    disabled_service = PaperSearchService(
        disabled_store,
        EvidenceService(disabled_store),
        KnowledgeService(disabled_store),
        network_enabled=True,
        connectors=[FakeSearchConnector("offline", records)],
        open_access=None,
    )

    disabled_outcome = disabled_service.search("project_1", ["offline"])

    assert len(disabled_outcome.papers) == 1
    assert disabled_resolver.paper_ids == []
    assert disabled_store.list(OPEN_ACCESS_RECORD_KIND) == []
