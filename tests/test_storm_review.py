from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoresearch.storm_review import (
    CorpusRM,
    ReviewSource,
    cited_sources,
    extract_abstract_from_markdown,
    load_review_corpus,
    review_quality_report,
)


def _source(source_id: str, doi: str, title: str, themes: tuple[str, ...]) -> ReviewSource:
    return ReviewSource(
        source_id=source_id,
        title=title,
        authors=("A. Author",),
        year=2020,
        journal="Journal",
        doi=doi,
        canonical_url=f"https://doi.org/{doi}",
        evidence_url=f"https://example.test/{source_id}",
        abstract=(
            "Molecular dynamics simulations examine void nucleation, dislocation plasticity, "
            "temperature, stress triaxiality, and coalescence in a metallic specimen. "
            "The abstract reports bounded atomistic observations."
        ),
        evidence_scope="public_abstract",
        themes=themes,
        crossref_update_status="not_checked",
    )


def test_extract_abstract_handles_linked_heading_and_blockquote():
    linked = "# Paper\n\n## [](https://example.test)Abstract\n\n" + "A" * 130 + "\n\n## Methods"
    quoted = "> Abstract: " + "B" * 140 + "\n\n# Introduction"

    assert extract_abstract_from_markdown(linked) == "A" * 130
    assert extract_abstract_from_markdown(quoted) == "B" * 140


def test_corpus_retriever_expands_chinese_mechanism_terms():
    void = _source("R01", "10.1/void", "Void coalescence in copper", ("void",))
    grain = _source("R02", "10.1/grain", "Grain boundary fracture", ("grain boundary",))
    retriever = CorpusRM([void, grain], k=1)

    result = retriever("孔洞聚集与位错机制")

    assert result[0]["url"] == void.canonical_url
    assert retriever.get_usage_and_reset() == {"CorpusRM": 1}


def test_corpus_loader_rejects_duplicate_dois(tmp_path: Path):
    source = _source("R01", "10.1/same", "One", ("void",)).to_dict()
    duplicate = {**source, "source_id": "R02"}
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps({"sources": [source, duplicate]}), encoding="utf-8")

    with pytest.raises(ValueError, match="duplicate DOIs"):
        load_review_corpus(path)


def test_citations_fail_closed_for_unknown_urls():
    source = _source("R01", "10.1/known", "Known", ("void",))
    references = {"url_to_unified_index": {"https://example.test/unknown": 1}}

    with pytest.raises(ValueError, match="outside the governed corpus"):
        cited_sources(references, [source])


def test_quality_report_detects_unknown_index_and_missing_coverage():
    source = _source("R01", "10.1/known", "Known", ("void",))
    references = {"url_to_unified_index": {source.canonical_url: 1}}
    manuscript = "# 短稿\n\n韧性断裂与分子动力学[2]。\n\n公开题录与公开摘要"

    report = review_quality_report(
        manuscript,
        references,
        [source],
        required_concepts={"expected_concept": ("not present",)},
    )

    assert report["status"] == "fail"
    assert report["unknown_citations"] == [2]
    assert "required_topic_coverage_missing" in report["failures"]


def test_quality_report_does_not_parse_crystal_direction_as_citation():
    source = _source("R01", "10.1/known", "Known", ("void",))
    references = {"url_to_unified_index": {source.canonical_url: 1}}
    manuscript = "沿[100]方向加载，而来源陈述使用引用[1]。公开题录与公开摘要"

    report = review_quality_report(manuscript, references, [source])

    assert report["unknown_citations"] == []
    assert report["ignored_crystallographic_directions"] == ["[100]"]
