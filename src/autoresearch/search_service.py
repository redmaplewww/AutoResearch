from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from autoresearch.contracts import (
    EvidenceGrade,
    EvidenceItem,
    EvidenceType,
    KnowledgePartition,
    PaperRecord,
    WikiPage,
)
from autoresearch.evidence import EvidenceService
from autoresearch.full_text_service import FullTextMaterializer
from autoresearch.knowledge import KnowledgeService
from autoresearch.llm import LLMService
from autoresearch.open_access_service import OpenAccessResolver
from autoresearch.storage import RecordStore


@dataclass
class SearchOutcome:
    papers: list[PaperRecord] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _CandidateDecision:
    paper: PaperRecord
    relevance_score: int | None


class ScholarlyConnector(Protocol):
    name: str

    def search(self, query: str, limit: int) -> list[dict[str, Any]]: ...


class OpenAlexConnector:
    name = "openalex"

    def search(self, query: str, limit: int) -> list[dict[str, Any]]:
        response = httpx.get(
            "https://api.openalex.org/works",
            params={"search": query, "per-page": limit},
            timeout=30,
        )
        response.raise_for_status()
        records = []
        for work in response.json().get("results", []):
            abstract_index = work.get("abstract_inverted_index") or {}
            positioned = [
                (position, word)
                for word, positions in abstract_index.items()
                for position in positions
            ]
            abstract = " ".join(word for _, word in sorted(positioned))
            records.append(
                {
                    "title": work.get("display_name") or "Untitled",
                    "abstract": abstract,
                    "authors": [
                        entry.get("author", {}).get("display_name", "")
                        for entry in work.get("authorships", [])
                        if entry.get("author")
                    ],
                    "year": work.get("publication_year"),
                    "doi": (work.get("doi") or "").removeprefix("https://doi.org/") or None,
                    "url": (work.get("primary_location") or {}).get("landing_page_url"),
                    "source_record_id": work.get("id"),
                }
            )
        return records


class CrossrefConnector:
    name = "crossref"

    def search(self, query: str, limit: int) -> list[dict[str, Any]]:
        response = httpx.get(
            "https://api.crossref.org/works",
            params={"query.bibliographic": query, "rows": limit},
            headers={"User-Agent": "AutoResearch/0.1 (mailto:noreply@example.invalid)"},
            timeout=30,
        )
        response.raise_for_status()
        records = []
        for work in response.json().get("message", {}).get("items", []):
            published = work.get("published-print") or work.get("published-online") or {}
            date_parts = published.get("date-parts") or [[None]]
            records.append(
                {
                    "title": (work.get("title") or ["Untitled"])[0],
                    "abstract": re.sub(r"<[^>]+>", " ", work.get("abstract") or "").strip(),
                    "authors": [
                        " ".join(filter(None, [author.get("given"), author.get("family")]))
                        for author in work.get("author", [])
                    ],
                    "year": date_parts[0][0],
                    "doi": work.get("DOI"),
                    "url": work.get("URL"),
                    "source_record_id": work.get("DOI"),
                }
            )
        return records


class SemanticScholarConnector:
    name = "semantic_scholar"

    def search(self, query: str, limit: int) -> list[dict[str, Any]]:
        response = httpx.get(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params={
                "query": query,
                "limit": limit,
                "fields": "title,abstract,authors,year,externalIds,url",
            },
            timeout=30,
        )
        response.raise_for_status()
        records = []
        for work in response.json().get("data", []):
            records.append(
                {
                    "title": work.get("title") or "Untitled",
                    "abstract": work.get("abstract") or "",
                    "authors": [author.get("name", "") for author in work.get("authors", [])],
                    "year": work.get("year"),
                    "doi": (work.get("externalIds") or {}).get("DOI"),
                    "url": work.get("url"),
                    "source_record_id": work.get("paperId"),
                }
            )
        return records


class PaperSearchService:
    def __init__(
        self,
        store: RecordStore,
        evidence: EvidenceService,
        knowledge: KnowledgeService,
        *,
        network_enabled: bool,
        connectors: list[ScholarlyConnector] | None = None,
        open_access: OpenAccessResolver | None = None,
        llm: LLMService | None = None,
        materializer: FullTextMaterializer | None = None,
    ):
        self.store = store
        self.evidence = evidence
        self.knowledge = knowledge
        self.network_enabled = network_enabled
        self.connectors = connectors or [
            OpenAlexConnector(),
            CrossrefConnector(),
            SemanticScholarConnector(),
        ]
        self.open_access = open_access
        self.llm = llm
        self.materializer = materializer

    @staticmethod
    def _dedupe_key(paper: PaperRecord) -> str:
        if paper.doi:
            return "doi:" + paper.doi.lower().strip()
        normalized = re.sub(r"\W+", "", paper.title.lower())
        return "title:" + normalized

    def _persist(self, paper: PaperRecord) -> tuple[PaperRecord, EvidenceItem]:
        self.store.put(
            "paper",
            paper.paper_id,
            paper,
            project_id=paper.project_id,
            partition=KnowledgePartition.PAPERS.value,
        )
        independent_source = paper.doi or paper.url or f"{paper.source}:{paper.source_record_id}"
        evidence = self.evidence.add(
            EvidenceItem(
                project_id=paper.project_id,
                evidence_type=EvidenceType.PAPER,
                grade=EvidenceGrade.E1,
                title=f"Bibliographic record: {paper.title}",
                claim="This scholarly record and its supplied abstract exist in the cited source.",
                source_uri=paper.url,
                source_id=paper.paper_id,
                locator="bibliographic record/abstract",
                independent_source=independent_source,
                metadata={"paper_id": paper.paper_id, "source": paper.source},
            ),
            actor="paper_search",
        )
        self.knowledge.add_page(
            WikiPage(
                page_id=paper.paper_id,
                project_id=paper.project_id,
                partition=KnowledgePartition.PAPERS,
                title=paper.title,
                body=paper.abstract or "No abstract was supplied.",
                tags=[paper.source, str(paper.year or "")],
                evidence_ids=[evidence.evidence_id],
                level=1,
            )
        )
        return paper, evidence

    def _persist_bibliographic(self, paper: PaperRecord) -> None:
        self.store.put(
            "paper",
            paper.paper_id,
            paper,
            project_id=paper.project_id,
            partition=KnowledgePartition.PAPERS.value,
        )

    @staticmethod
    def _normalized_tokens(value: str) -> list[str]:
        return re.findall(r"\w+", value.lower(), flags=re.UNICODE)

    @classmethod
    def _lexical_score(cls, paper: PaperRecord, queries: list[str]) -> float:
        title = cls._normalized_tokens(paper.title)
        abstract = cls._normalized_tokens(paper.abstract)
        title_set = set(title)
        abstract_set = set(abstract)
        best = 0.0
        for query in queries:
            query_tokens = set(cls._normalized_tokens(query))
            if not query_tokens:
                continue
            score = 2 * len(query_tokens & title_set) + len(query_tokens & abstract_set)
            query_text = " ".join(cls._normalized_tokens(query))
            document_text = " ".join(title + abstract)
            if query_text and query_text in document_text:
                score += 0.5
            best = max(best, float(score))
        return best

    @classmethod
    def _identity(cls, paper: PaperRecord) -> str:
        return (paper.doi or "").strip().lower() or " ".join(cls._normalized_tokens(paper.title))

    def _semantic_screen_batches(
        self,
        queries: list[str],
        candidates: list[PaperRecord],
        diagnostics: list[str],
        *,
        relevance_context: str | None = None,
    ) -> dict[str, int | None]:
        decisions: dict[str, int | None] = {}
        if not candidates:
            return decisions
        if self.llm is None or not getattr(self.llm, "available", True):
            diagnostics.append(
                "LLM semantic relevance screening unavailable; all connector candidates "
                "retained for lexical fallback ordering."
            )
            return {paper.paper_id: None for paper in candidates}

        context = relevance_context or "\n".join(f"- {query}" for query in queries if query.strip())
        batch_size = 8
        abstract_limit = 1200
        for batch_number, start in enumerate(range(0, len(candidates), batch_size), start=1):
            batch = candidates[start : start + batch_size]
            requested_ids = [paper.paper_id for paper in batch]
            payload = [
                {
                    "paper_id": paper.paper_id,
                    "title": paper.title,
                    "abstract": (paper.abstract or "")[:abstract_limit],
                }
                for paper in batch
            ]
            user = (
                f"Original research intent:\n{context}\n\n"
                "Judge each paper only for whether it is worth sending to Reader. "
                "Papers:\n"
                f"{json.dumps(payload, ensure_ascii=False)}"
            )
            try:
                result = self.llm.complete_json(
                    system=(
                        "Return JSON exactly as {\"scores\":[{\"paper_id\":\"...\","
                        "\"relevance_score\":0}]}. Include every requested paper exactly once. "
                        "Scores: 0 clearly unrelated, 1 weakly related, 2 relevant, "
                        "3 highly relevant. Judge relevance to the original research intent only; "
                        "do not judge scientific truth, evidence validity, or conclusions."
                    ),
                    user=user,
                )
                batch_scores = self._validate_batch_scores(result, requested_ids)
            except Exception as exc:
                diagnostics.append(
                    f"LLM semantic screening failed for batch {batch_number} "
                    f"({len(batch)} papers): {type(exc).__name__}; batch retained unscored."
                )
                continue
            decisions.update(batch_scores)
        return decisions

    @staticmethod
    def _validate_batch_scores(
        result: object, requested_ids: list[str]
    ) -> dict[str, int]:
        if not isinstance(result, dict) or not isinstance(result.get("scores"), list):
            raise ValueError("invalid batch response")
        scores = result["scores"]
        if len(scores) != len(requested_ids):
            raise ValueError("batch response count mismatch")
        requested = set(requested_ids)
        validated: dict[str, int] = {}
        for item in scores:
            if not isinstance(item, dict):
                raise ValueError("invalid batch score item")
            paper_id = item.get("paper_id")
            score = item.get("relevance_score")
            if paper_id not in requested or paper_id in validated:
                raise ValueError("unknown or duplicate paper_id")
            if not isinstance(score, int) or isinstance(score, bool) or score not in {0, 1, 2, 3}:
                raise ValueError("invalid relevance score")
            validated[paper_id] = score
        if set(validated) != requested:
            raise ValueError("missing paper_id")
        return validated

    @classmethod
    def _fallback_order(
        cls, candidates: list[PaperRecord], queries: list[str]
    ) -> list[_CandidateDecision]:
        return [
            _CandidateDecision(paper, None)
            for paper in sorted(
                candidates,
                key=lambda paper: (-cls._lexical_score(paper, queries), cls._identity(paper)),
            )
        ]

    @classmethod
    def _workset(
        cls,
        seeds: list[PaperRecord],
        connector_decisions: list[_CandidateDecision],
        queries: list[str],
        diagnostics: list[str],
    ) -> tuple[list[PaperRecord], list[PaperRecord]]:
        relevant = [
            decision
            for decision in connector_decisions
            if decision.relevance_score is None or decision.relevance_score >= 2
        ]
        ordered = sorted(
            relevant,
            key=lambda decision: (
                2 if decision.relevance_score is None else 3 - decision.relevance_score,
                -cls._lexical_score(decision.paper, queries)
                if decision.relevance_score is None
                else 0,
                cls._identity(decision.paper),
            ),
        )
        if len(seeds) > 20:
            diagnostics.append(
                f"{len(seeds) - 20} explicit seed papers deferred because the Reader "
                "workset is capped at 20."
            )
        capacity = max(0, 20 - len(seeds))
        current = [*seeds[:20], *(decision.paper for decision in ordered[:capacity])]
        deferred = [*seeds[20:], *(decision.paper for decision in ordered[capacity:])]
        if deferred:
            diagnostics.append(
                f"{len(deferred)} relevant or fail-open connector/seed candidates deferred by "
                "the Reader workset limit."
            )
        return current, deferred

    def search(
        self,
        project_id: str,
        queries: list[str],
        *,
        seed_papers: list[PaperRecord] | None = None,
        per_connector_limit: int = 5,
        relevance_context: str | None = None,
    ) -> SearchOutcome:
        outcome = SearchOutcome()
        seeds = list(seed_papers or [])
        discovered: list[PaperRecord] = []
        if not self.network_enabled:
            outcome.diagnostics.append(
                "Network search is disabled; only user-supplied seed papers were processed."
            )
        else:
            for query in queries:
                for connector in self.connectors:
                    try:
                        for raw in connector.search(query, per_connector_limit):
                            discovered.append(
                                PaperRecord(project_id=project_id, source=connector.name, **raw)
                            )
                    except Exception as exc:
                        outcome.diagnostics.append(
                            f"{connector.name} failed for query {query!r}: {type(exc).__name__}"
                        )

        seen: set[str] = set()
        unique_seeds: list[PaperRecord] = []
        unique_discovered: list[PaperRecord] = []
        for candidates, destination in (
            (seeds, unique_seeds),
            (discovered, unique_discovered),
        ):
            for paper in candidates:
                if paper.project_id != project_id:
                    paper = paper.model_copy(update={"project_id": project_id})
                key = self._dedupe_key(paper)
                if key in seen:
                    continue
                seen.add(key)
                destination.append(paper)

        all_candidates = [*unique_seeds, *unique_discovered]
        for paper in all_candidates:
            self._persist_bibliographic(paper)

        scores = self._semantic_screen_batches(
            queries,
            unique_discovered,
            outcome.diagnostics,
            relevance_context=relevance_context,
        )
        if self.llm is None or not getattr(self.llm, "available", True):
            connector_decisions = self._fallback_order(unique_discovered, queries)
        else:
            connector_decisions = [
                _CandidateDecision(paper, scores.get(paper.paper_id))
                for paper in unique_discovered
            ]
        current, deferred = self._workset(
            unique_seeds,
            connector_decisions,
            queries,
            outcome.diagnostics,
        )
        for paper in current:
            persisted, _ = self._persist(paper)
            oa_record = None
            if self.open_access is not None:
                oa_record = self.open_access.resolve(persisted)
            if self.materializer is not None and oa_record is not None:
                materialized = self.materializer.materialize(persisted, oa_record)
                persisted = materialized.paper
                outcome.diagnostics.extend(materialized.diagnostics)
            outcome.papers.append(persisted)

        if not outcome.papers:
            outcome.diagnostics.append(
                "No papers were found; downstream reading is blocked instead of inventing records."
            )
        self.store.append_event(
            "papers.search_completed",
            {
                "queries": queries,
                "paper_ids": [paper.paper_id for paper in outcome.papers],
                "reader_workset_paper_ids": [paper.paper_id for paper in outcome.papers],
                "deferred_paper_ids": [paper.paper_id for paper in deferred],
                "diagnostics": outcome.diagnostics,
            },
            project_id=project_id,
            actor="paper_search",
        )
        return outcome
