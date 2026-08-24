from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from autoresearch.contracts import (
    OpenAccessRecord,
    OpenAccessStatus,
    PaperRecord,
)
from autoresearch.storage import RecordStore

OPEN_ACCESS_RECORD_KIND = "paper_open_access"


@dataclass(frozen=True)
class OpenAccessLookupResult:
    """A provider's report about a paper's legally available full text."""

    fulltext_url: str | None = None
    license: str | None = None
    diagnostics: list[str] = field(default_factory=list)


class OpenAccessProvider(Protocol):
    """Read-only OA lookup provider used by :class:`OpenAccessResolver`."""

    name: str

    def lookup(self, paper: PaperRecord) -> OpenAccessLookupResult: ...


class UnpaywallProvider:
    name = "unpaywall"

    def __init__(self, email: str, timeout: float = 30.0) -> None:
        self.email = email
        self.timeout = timeout

    def lookup(self, paper: PaperRecord) -> OpenAccessLookupResult:
        if not paper.doi:
            return OpenAccessLookupResult()

        response = httpx.get(
            f"https://api.unpaywall.org/v2/{paper.doi}",
            params={"email": self.email},
            timeout=self.timeout,
        )

        if response.status_code == 404:
            return OpenAccessLookupResult(
                diagnostics=["unpaywall: DOI not found"]
            )

        response.raise_for_status()

        payload = response.json()

        if not payload.get("is_oa"):
            return OpenAccessLookupResult(
                diagnostics=["unpaywall: no OA location found"]
            )

        location = payload.get("best_oa_location") or {}

        fulltext_url = (
            location.get("url_for_pdf")
            or location.get("url_for_landing_page")
            or location.get("url")
        )

        return OpenAccessLookupResult(
            fulltext_url=fulltext_url,
            license=location.get("license"),
        )


class OpenAlexOAProvider:
    name = "openalex"

    def __init__(self, timeout: float = 30.0) -> None:
        self.timeout = timeout

    def lookup(self, paper: PaperRecord) -> OpenAccessLookupResult:
        if not paper.doi:
            return OpenAccessLookupResult()

        response = httpx.get(
            f"https://api.openalex.org/works/https://doi.org/{paper.doi}",
            timeout=self.timeout,
        )

        if response.status_code == 404:
            return OpenAccessLookupResult(
                diagnostics=["openalex: DOI not found"]
            )

        response.raise_for_status()

        payload = response.json()
        location = payload.get("best_oa_location") or {}

        fulltext_url = (
            location.get("pdf_url")
            or location.get("landing_page_url")
            or (payload.get("open_access") or {}).get("oa_url")
        )

        if not fulltext_url:
            return OpenAccessLookupResult(
                diagnostics=["openalex: no OA location found"]
            )

        return OpenAccessLookupResult(
            fulltext_url=fulltext_url,
            license=location.get("license"),
        )


class OpenAccessResolver:
    """Resolve and persist the latest legal OA entry point for a paper."""

    def __init__(
        self,
        store: RecordStore,
        providers: Sequence[OpenAccessProvider],
    ) -> None:
        self.store = store
        self.providers = tuple(providers)

    def resolve(self, paper: PaperRecord) -> OpenAccessRecord:
        if not paper.doi:
            record = OpenAccessRecord(
                paper_id=paper.paper_id,
                project_id=paper.project_id,
                status=OpenAccessStatus.UNKNOWN,
                diagnostics=["OA lookup skipped because paper has no DOI."],
            )
            self._persist(record)
            return record

        checked_sources: list[str] = []
        diagnostics: list[str] = []
        provider_failed = False

        for provider in self.providers:
            provider_name = provider.name
            checked_sources.append(provider_name)

            try:
                result = provider.lookup(paper)
            except Exception as exc:
                provider_failed = True
                diagnostics.append(
                    f"{provider_name} failed: {type(exc).__name__}"
                )
                continue

            diagnostics.extend(result.diagnostics)

            if result.fulltext_url and result.fulltext_url.strip():
                record = OpenAccessRecord(
                    paper_id=paper.paper_id,
                    project_id=paper.project_id,
                    status=OpenAccessStatus.OPEN_ACCESS,
                    fulltext_url=result.fulltext_url,
                    license=result.license,
                    source=provider_name,
                    checked_sources=checked_sources,
                    diagnostics=diagnostics,
                )
                self._persist(record)
                return record

        status = (
            OpenAccessStatus.UNKNOWN
            if provider_failed
            else OpenAccessStatus.NO_OPEN_FULLTEXT_FOUND
        )

        record = OpenAccessRecord(
            paper_id=paper.paper_id,
            project_id=paper.project_id,
            status=status,
            checked_sources=checked_sources,
            diagnostics=diagnostics,
        )
        self._persist(record)
        return record

    def _persist(self, record: OpenAccessRecord) -> None:
        self.store.put(
            OPEN_ACCESS_RECORD_KIND,
            record.paper_id,
            record,
            project_id=record.project_id,
        )
