from __future__ import annotations

import hashlib
import html
import json
import math
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_HTML_TAG = re.compile(r"<[^>]+>")
_TOKEN = re.compile(r"[a-z][a-z0-9-]{1,}|\d+(?:\.\d+)?|[\u4e00-\u9fff]{2,}")
_CITATION = re.compile(r"\[(\d+)\]")
_DOI_PREFIX = "https://doi.org/"


def _clean_text(value: str) -> str:
    value = html.unescape(_HTML_TAG.sub(" ", value or ""))
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def _normalize_doi(value: str) -> str:
    value = value.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if value.startswith(prefix):
            value = value[len(prefix) :]
    return value.rstrip("/.,; ")


@dataclass(frozen=True)
class ReviewSource:
    source_id: str
    title: str
    authors: tuple[str, ...]
    year: int
    journal: str
    doi: str
    canonical_url: str
    evidence_url: str
    abstract: str
    evidence_scope: str
    themes: tuple[str, ...]
    crossref_update_status: str

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ReviewSource:
        doi = _normalize_doi(str(raw["doi"]))
        canonical_url = str(raw.get("canonical_url") or f"{_DOI_PREFIX}{doi}")
        return cls(
            source_id=str(raw["source_id"]),
            title=_clean_text(str(raw["title"])),
            authors=tuple(_clean_text(str(item)) for item in raw.get("authors", [])),
            year=int(raw["year"]),
            journal=_clean_text(str(raw.get("journal", ""))),
            doi=doi,
            canonical_url=canonical_url,
            evidence_url=str(raw["evidence_url"]),
            abstract=_clean_text(str(raw["abstract"])),
            evidence_scope=str(raw.get("evidence_scope", "public_abstract")),
            themes=tuple(str(item) for item in raw.get("themes", [])),
            crossref_update_status=str(raw.get("crossref_update_status", "not_checked")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "title": self.title,
            "authors": list(self.authors),
            "year": self.year,
            "journal": self.journal,
            "doi": self.doi,
            "canonical_url": self.canonical_url,
            "evidence_url": self.evidence_url,
            "abstract": self.abstract,
            "evidence_scope": self.evidence_scope,
            "themes": list(self.themes),
            "crossref_update_status": self.crossref_update_status,
        }


def load_review_corpus(path: Path) -> list[ReviewSource]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw["sources"] if isinstance(raw, dict) else raw
    sources = [ReviewSource.from_dict(item) for item in items]
    if not sources:
        raise ValueError("review corpus is empty")
    ids = [item.source_id for item in sources]
    dois = [item.doi for item in sources]
    if len(ids) != len(set(ids)):
        raise ValueError("review corpus contains duplicate source IDs")
    if len(dois) != len(set(dois)):
        raise ValueError("review corpus contains duplicate DOIs")
    for source in sources:
        if len(source.abstract) < 120:
            raise ValueError(f"abstract is too short: {source.source_id}")
        if source.evidence_scope != "public_abstract":
            raise ValueError(f"unsupported evidence scope: {source.source_id}")
    return sources


def corpus_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_abstract_from_markdown(markdown: str) -> str | None:
    """Extract a public abstract from common publisher/repository Markdown layouts."""

    text = markdown.replace("\r\n", "\n")
    patterns = (
        r"(?ims)^#{1,5}\s*(?:\[[^\]]*\]\([^\)]*\)\s*)?abstract\s*$\n+"
        r"(.+?)(?=^#{1,5}\s|^\*?keywords?\*?\s*:|\Z)",
        r"(?ims)^#{1,5}\s*resumen\s*$\n+(.+?)(?=^#{1,5}\s|\Z)",
        r"(?ims)^>\s*abstract\s*:\s*(.+?)(?=^#{1,5}\s|^>\s*keywords?\s*:|\Z)",
        r"(?ims)^\s*ABSTRACT\s*$\n+(.+?)(?=^\s*(?:1\.?\s+)?INTRODUCTION\s*$|\Z)",
        r"(?ims)^\s*Abstract\s*[:.-]?\s*$\n+(.+?)(?=^\s*(?:Keywords?|Introduction)\s*[:.-]?\s*$|\Z)",
        r"(?ims)^\s*Abstract\s+(.+?)(?=^\s*(?:Keywords?|1\.?\s+Introduction)\b|\Z)",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        candidate = match.group(1)
        candidate = re.sub(r"!\[[^\]]*\]\([^\)]*\)", " ", candidate)
        candidate = re.sub(r"\[([^\]]+)\]\([^\)]*\)", r"\1", candidate)
        candidate = re.sub(r"^>\s?", "", candidate, flags=re.MULTILINE)
        candidate = _clean_text(candidate)
        if len(candidate) >= 120:
            return candidate
    return None


def _expanded_text(value: str, aliases: dict[str, tuple[str, ...]]) -> str:
    lowered = value.lower()
    additions: list[str] = []
    for term, equivalents in aliases.items():
        if term in lowered or any(alias in lowered for alias in equivalents):
            additions.extend(equivalents)
            additions.append(term)
    return f"{lowered} {' '.join(additions)}"


def _tokens(value: str, aliases: dict[str, tuple[str, ...]]) -> list[str]:
    raw = _TOKEN.findall(_expanded_text(value, aliases))
    output: list[str] = []
    for token in raw:
        output.append(token)
        if re.fullmatch(r"[\u4e00-\u9fff]{3,}", token):
            output.extend(token[index : index + 2] for index in range(len(token) - 1))
    return output


class CorpusRM:
    """Deterministic local retriever that satisfies STORM's retrieval contract."""

    def __init__(
        self,
        sources: Iterable[ReviewSource],
        *,
        k: int = 5,
        aliases: dict[str, tuple[str, ...]] | None = None,
    ):
        self.sources = list(sources)
        self.k = k
        self.aliases = aliases or {}
        self.usage = 0
        self._document_tokens: dict[str, Counter[str]] = {}
        document_frequency: Counter[str] = Counter()
        for source in self.sources:
            text = " ".join([source.title, source.abstract, " ".join(source.themes)])
            counts = Counter(_tokens(text, self.aliases))
            self._document_tokens[source.source_id] = counts
            document_frequency.update(counts)
        total = max(len(self.sources), 1)
        self._idf = {
            token: math.log((total + 1) / (frequency + 0.5)) + 1
            for token, frequency in document_frequency.items()
        }

    def _score(self, source: ReviewSource, query: str) -> float:
        query_tokens = _tokens(query, self.aliases)
        document = self._document_tokens[source.source_id]
        overlap = sum(
            self._idf.get(token, 1.0) * min(document.get(token, 0), 3) for token in query_tokens
        )
        expanded_query = _expanded_text(query, self.aliases)
        title_and_themes = _expanded_text(f"{source.title} {' '.join(source.themes)}", self.aliases)
        phrase_boost = sum(
            2.5
            for phrase in self.aliases.values()
            for alias in phrase
            if alias in expanded_query and alias in title_and_themes
        )
        return overlap + phrase_boost

    def forward(
        self,
        query_or_queries: str | list[str],
        exclude_urls: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        queries = [query_or_queries] if isinstance(query_or_queries, str) else query_or_queries
        excluded = set(exclude_urls or [])
        self.usage += len(queries)
        best_scores: dict[str, float] = {}
        for query in queries:
            for source in self.sources:
                if source.canonical_url in excluded:
                    continue
                best_scores[source.source_id] = max(
                    best_scores.get(source.source_id, 0.0), self._score(source, query)
                )
        ordered = sorted(
            (source for source in self.sources if source.source_id in best_scores),
            key=lambda source: (-best_scores[source.source_id], source.source_id),
        )[: self.k]
        return [
            {
                "url": source.canonical_url,
                "title": source.title,
                "description": (
                    f"Public abstract evidence; DOI {source.doi}; "
                    f"themes: {', '.join(source.themes)}"
                ),
                "snippets": [source.abstract],
            }
            for source in ordered
        ]

    __call__ = forward

    def get_usage_and_reset(self) -> dict[str, int]:
        usage = self.usage
        self.usage = 0
        return {"CorpusRM": usage}


def source_lookup(sources: Iterable[ReviewSource]) -> dict[str, ReviewSource]:
    lookup: dict[str, ReviewSource] = {}
    for source in sources:
        lookup[source.canonical_url.rstrip("/")] = source
        lookup[f"{_DOI_PREFIX}{source.doi}".rstrip("/")] = source
    return lookup


def cited_sources(
    references: dict[str, Any], sources: Iterable[ReviewSource]
) -> list[tuple[int, ReviewSource]]:
    lookup = source_lookup(sources)
    indexed: list[tuple[int, ReviewSource]] = []
    for url, index in references.get("url_to_unified_index", {}).items():
        source = lookup.get(str(url).rstrip("/"))
        if source is None:
            raise ValueError(f"STORM cited a URL outside the governed corpus: {url}")
        indexed.append((int(index), source))
    return sorted(indexed)


def render_reference_list(indexed: Iterable[tuple[int, ReviewSource]]) -> str:
    lines = ["# 参考文献", ""]
    for index, source in indexed:
        author_text = ", ".join(source.authors[:6]) or "作者信息见 DOI"
        if len(source.authors) > 6:
            author_text += ", et al."
        journal = f" *{source.journal}*." if source.journal else ""
        lines.append(
            f"{index}. {author_text}. {source.title}.{journal} "
            f"{source.year}. DOI: [{source.doi}]({source.canonical_url})."
        )
    return "\n".join(lines).rstrip() + "\n"


def compose_manuscript(
    article: str,
    references: dict[str, Any],
    sources: Iterable[ReviewSource],
) -> tuple[str, list[tuple[int, ReviewSource]]]:
    article = article.strip().strip("`").strip()
    article = re.split(r"(?im)^#\s*(?:参考文献|references)\s*$", article)[0].rstrip()
    indexed = cited_sources(references, sources)
    boundary = (
        "> 证据边界：本文由受管模型生成，事实依据限于下列文献的公开题录与公开摘要；"
        "未进行逐篇全文方法学复核。文中的综合判断是跨文献归纳，不是本流程新产生的"
        "实验或观测结果。"
    )
    manuscript = f"{article}\n\n{boundary}\n\n{render_reference_list(indexed)}"
    return manuscript, indexed


def review_quality_report(
    manuscript: str,
    references: dict[str, Any],
    sources: Iterable[ReviewSource],
    *,
    required_concepts: dict[str, tuple[str, ...]] | None = None,
) -> dict[str, Any]:
    source_list = list(sources)
    indexed = cited_sources(references, source_list)
    known = {index for index, _ in indexed}
    citations = []
    crystallographic_directions: list[str] = []
    for match in _CITATION.finditer(manuscript):
        value = int(match.group(1))
        prefix = manuscript[max(0, match.start() - 8) : match.start()]
        suffix = manuscript[match.end() : match.end() + 12]
        if value in {100, 110, 111, 112} and re.search(r"(?:沿|晶向|取向|方向|加载于)\s*$", prefix):
            crystallographic_directions.append(match.group(0))
            continue
        if value in {100, 110, 111, 112} and re.match(r"\s*(?:单轴|晶向|取向|方向)", suffix):
            crystallographic_directions.append(match.group(0))
            continue
        citations.append(value)
    unknown = sorted(set(citations) - known)
    coverage_terms = required_concepts or {}
    coverage = {
        name: any(term in manuscript for term in terms) for name, terms in coverage_terms.items()
    }
    placeholders = sorted(
        pattern
        for pattern in ("TODO", "TBD", "待补充", "待填写", "lorem ipsum")
        if pattern.lower() in manuscript.lower()
    )
    secret_markers = bool(
        re.search(
            r"(?i)(?:api[_-]?key\s*[:=]|authorization:\s*bearer|sk-[a-z0-9]{16,})",
            manuscript,
        )
    )
    body = re.split(r"(?m)^# 参考文献\s*$", manuscript)[0]
    chinese_characters = len(re.findall(r"[\u4e00-\u9fff]", body))
    failures: list[str] = []
    if chinese_characters < 4500:
        failures.append("manuscript_has_fewer_than_4500_chinese_characters")
    if len(known) < 12:
        failures.append("fewer_than_12_cited_sources")
    if len(citations) < 18:
        failures.append("fewer_than_18_in_text_citations")
    if unknown:
        failures.append("unknown_citation_indices")
    missing_coverage = [name for name, present in coverage.items() if not present]
    if required_concepts and missing_coverage:
        failures.append("required_topic_coverage_missing")
    if placeholders:
        failures.append("placeholder_text_present")
    if secret_markers:
        failures.append("secret_like_text_present")
    if "公开题录与公开摘要" not in manuscript:
        failures.append("abstract_evidence_boundary_missing")
    return {
        "status": "pass" if not failures else "fail",
        "failures": failures,
        "metrics": {
            "chinese_characters": chinese_characters,
            "in_text_citation_occurrences": len(citations),
            "unique_in_text_citations": len(set(citations)),
            "cited_sources": len(known),
            "corpus_sources": len(source_list),
        },
        "coverage": coverage,
        "missing_coverage": missing_coverage,
        "unknown_citations": unknown,
        "ignored_crystallographic_directions": crystallographic_directions,
        "placeholders": placeholders,
        "secret_like_text_present": secret_markers,
    }


def render_quality_report(report: dict[str, Any]) -> str:
    metrics = report["metrics"]
    lines = [
        "# STORM + GLM-5.2 综述质量报告",
        "",
        f"- 结论：`{report['status'].upper()}`",
        f"- 中文字符数：{metrics['chinese_characters']}",
        f"- 正文引用出现次数：{metrics['in_text_citation_occurrences']}",
        f"- 正文唯一引用数：{metrics['unique_in_text_citations']}",
        f"- 被引来源/语料来源：{metrics['cited_sources']}/{metrics['corpus_sources']}",
        f"- 未知引用：{report['unknown_citations'] or '无'}",
        f"- 占位符：{report['placeholders'] or '无'}",
        f"- 类密钥文本：{report['secret_like_text_present']}",
        "",
        "## 主题覆盖",
        "",
    ]
    lines.extend(
        f"- [{'x' if present else ' '}] {name}" for name, present in report["coverage"].items()
    )
    lines.extend(
        [
            "",
            "## 证据边界",
            "",
            "本报告检查结构、引用解析、主题覆盖、占位符和类密钥文本，不替代逐篇全文审读或领域同行评议。",
        ]
    )
    if report["failures"]:
        lines.extend(["", "## 未通过项", ""])
        lines.extend(f"- {item}" for item in report["failures"])
    return "\n".join(lines).rstrip() + "\n"
