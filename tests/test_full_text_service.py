from __future__ import annotations

from io import BytesIO
from pathlib import Path

import httpx
from pypdf import PdfWriter

from autoresearch.contracts import (
    KnowledgePartition,
    OpenAccessRecord,
    OpenAccessStatus,
    PaperRecord,
    WikiPage,
)
from autoresearch.evidence import EvidenceService
from autoresearch.full_text_service import FullTextMaterializer
from autoresearch.knowledge import KnowledgeService
from autoresearch.reader_service import PaperReaderService
from autoresearch.search_service import PaperSearchService
from autoresearch.storage import RecordStore


def _pdf_bytes() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(output)
    return output.getvalue()


def _paper() -> PaperRecord:
    return PaperRecord(
        paper_id="paper_1",
        project_id="project_1",
        title="Legal OA PDF",
        doi="10.1234/legal-oa",
        source="test",
    )


def _oa(url: str | None = "https://example.test/paper.pdf") -> OpenAccessRecord:
    return OpenAccessRecord(
        paper_id="paper_1",
        project_id="project_1",
        status=OpenAccessStatus.OPEN_ACCESS,
        fulltext_url=url,
    )


def _materializer(
    tmp_path: Path, handler, *, max_bytes: int = 25 * 1024 * 1024
) -> tuple[FullTextMaterializer, RecordStore]:
    store = RecordStore(tmp_path / "records.sqlite3")
    projects_dir = tmp_path / "paper-projects"
    (projects_dir / "project_1" / "02_literature").mkdir(parents=True)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return FullTextMaterializer(store, projects_dir, max_bytes=max_bytes, client=client), store


class StaticConnector:
    name = "offline"

    def search(self, query: str, limit: int) -> list[dict[str, str]]:
        return [{"title": "Integrated PDF", "doi": "10.1234/integrated"}]


class StaticResolver:
    def resolve(self, paper: PaperRecord) -> OpenAccessRecord:
        return OpenAccessRecord(
            paper_id=paper.paper_id,
            project_id=paper.project_id,
            status=OpenAccessStatus.OPEN_ACCESS,
            fulltext_url="https://example.test/paper.pdf",
        )


def test_materializes_pdf_persists_path_and_reader_consumes_it(tmp_path: Path):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            headers={"content-type": "application/pdf"},
            content=_pdf_bytes(),
        )

    materializer, store = _materializer(tmp_path, handler)
    result = materializer.materialize(_paper(), _oa())

    assert result.diagnostics == []
    assert result.paper.full_text_path is not None
    assert Path(result.paper.full_text_path).is_file()
    assert "02_literature" in result.paper.full_text_path
    assert store.get("paper", "paper_1")["full_text_path"] == result.paper.full_text_path
    knowledge = KnowledgeService(store)
    knowledge.add_page(
        WikiPage(
            page_id=result.paper.paper_id,
            project_id=result.paper.project_id,
            partition=KnowledgePartition.PAPERS,
            title=result.paper.title,
            body="test paper",
        )
    )
    reader = PaperReaderService(store, EvidenceService(store), knowledge)
    card, _ = reader.read(result.paper)
    assert card.locators == ["p.1"]

    repeated = materializer.materialize(result.paper, _oa())
    assert repeated.paper.full_text_path == result.paper.full_text_path
    assert calls == 1


def test_download_failures_and_oversized_content_leave_path_unset(tmp_path: Path):
    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("offline", request=request)

    failing, _ = _materializer(tmp_path / "failure", failing_handler)
    failed = failing.materialize(_paper(), _oa())
    assert failed.paper.full_text_path is None
    assert failed.diagnostics and "failed" in failed.diagnostics[0]

    def oversized_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/pdf", "content-length": "100"},
            content=b"x",
        )

    oversized, _ = _materializer(tmp_path / "oversized", oversized_handler, max_bytes=10)
    result = oversized.materialize(_paper(), _oa())
    assert result.paper.full_text_path is None
    assert result.diagnostics == [
        "Full-text materialization failed for paper_1: "
        "ValueError: response exceeds maximum download size; paper retained."
    ]


def test_streaming_size_limit_applies_without_content_length(tmp_path: Path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/pdf"},
            stream=httpx.ByteStream(b"x" * 11),
        )

    materializer, _ = _materializer(tmp_path, handler, max_bytes=10)
    result = materializer.materialize(_paper(), _oa())

    assert result.paper.full_text_path is None
    assert result.diagnostics == [
        "Full-text materialization failed for paper_1: "
        "ValueError: response exceeds maximum download size; paper retained."
    ]


def test_rejects_non_document_and_skips_ineligible_records(tmp_path: Path):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<html>paywall</html>",
        )

    materializer, _ = _materializer(tmp_path, handler)
    unsupported = materializer.materialize(_paper(), _oa())
    assert unsupported.paper.full_text_path is None
    assert unsupported.diagnostics == [
        "Full-text materialization failed for paper_1: "
        "ValueError: unsupported content type: text/html; paper retained."
    ]

    non_oa = _oa()
    non_oa.status = OpenAccessStatus.NO_OPEN_FULLTEXT_FOUND
    assert materializer.materialize(_paper(), non_oa).paper.full_text_path is None
    assert materializer.materialize(_paper(), _oa(None)).paper.full_text_path is None
    assert calls == 1


def test_search_materializes_resolved_oa_pdf(tmp_path: Path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/pdf"},
            content=_pdf_bytes(),
        )

    materializer, store = _materializer(tmp_path, handler)
    service = PaperSearchService(
        store,
        EvidenceService(store),
        KnowledgeService(store),
        network_enabled=True,
        connectors=[StaticConnector()],
        open_access=StaticResolver(),
        materializer=materializer,
    )
    outcome = service.search("project_1", ["integrated"])

    assert len(outcome.papers) == 1
    path = outcome.papers[0].full_text_path
    assert path is not None and Path(path).is_file()
    assert store.get("paper", outcome.papers[0].paper_id)["full_text_path"] == path
