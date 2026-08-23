from __future__ import annotations

import json
from pathlib import Path

from autoresearch.agent_review import (
    REQUIRED_HEADINGS,
    AgentReviewService,
    ScientificReviewSkillLoader,
    _blind_pair,
    _numbered_manuscript,
    _parse_editor_markdown,
    _sections,
    _validate_grounding,
    document_metrics,
)
from autoresearch.llm import LLMJsonResult
from autoresearch.storm_review import load_review_corpus

ROOT = Path(__file__).resolve().parents[1]
CORPUS = (
    ROOT
    / "paper-projects"
    / "md-metal-ductile-fracture-review"
    / "02_literature"
    / "REVIEW_CORPUS.json"
)


class FakeLLM:
    def __init__(self, responses: list[dict[str, object]]):
        self.responses = list(responses)
        self.users: list[str] = []

    def complete_json_result(
        self, *, system: str, user: str, max_tokens: int | None = None
    ) -> LLMJsonResult:
        assert "autoresearch-scientific-review" in system or "匿名综述" in system
        assert max_tokens is not None
        self.users.append(user)
        return LLMJsonResult(
            data=self.responses.pop(0),
            model="glm-5.2",
            provider="glm",
            receipts=[{"id": "fake", "usage": {}}],
        )


def _long_sections() -> dict[str, str]:
    source_ids = "".join(f"[R{index:02d}]" for index in range(1, 22))
    paragraph = (
        "分子动力学研究把韧性断裂理解为孔洞形核、孔洞长大与孔洞聚集相互衔接的"
        "过程，位错、孪晶、剪切局域化和晶界活动改变局部塑性承担方式。应力三轴度、"
        "应变率、温度与晶粒尺寸共同限定机制比较，连续体多尺度建模还需明确对应关系。"
        + source_ids
    )
    return {heading: paragraph * 4 for heading in REQUIRED_HEADINGS}


def _plan() -> dict[str, object]:
    return {
        "central_thesis": "缺陷载体与孔洞演化共同选择断裂路径",
        "section_plans": [
            {
                "heading": heading,
                "purpose": "综合",
                "claims": [{"claim": "综合来源", "source_ids": ["R01", "R02"]}],
                "tension": "条件差异",
            }
            for heading in REQUIRED_HEADINGS
        ],
        "terminology": {"void": "孔洞"},
    }


def test_review_skill_is_bundled_and_hashed() -> None:
    status = ScientificReviewSkillLoader.safe_status()
    assert status["available"] is True
    assert status["name"] == "autoresearch-scientific-review"
    assert len(status["sha256"]) == 64


def test_internal_writer_review_uses_corpus_without_baseline() -> None:
    sections = _long_sections()
    fake = FakeLLM(
        [
            _plan(),
            {"title": "测试综述", "sections": sections},
            {"title": "测试综述", "sections": sections},
        ]
    )
    service = AgentReviewService(fake)  # type: ignore[arg-type]
    result = service.generate(CORPUS)
    assert result["grounding"]["status"] == "pass"
    assert result["quality"]["status"] == "pass"
    assert "# 参考文献" in result["manuscript"]
    assert all("MANUSCRIPT_REVIEW.md" not in user for user in fake.users)


def test_unknown_citation_and_outside_number_fail_closed() -> None:
    sources = load_review_corpus(CORPUS)
    article = "孔洞形核与位错竞争[R99]，并报告了 999999 个样本。" * 300
    report = _validate_grounding(article, sources)
    assert "unknown_source_ids" in report["failures"]
    assert "numbers_outside_source_corpus" in report["failures"]


def test_citations_are_renumbered_by_first_use() -> None:
    sources = load_review_corpus(CORPUS)
    manuscript, mapping, references = _numbered_manuscript("结论[R03][R01][R03]", sources)
    assert "结论[1][2][1]" in manuscript
    assert mapping == {"R03": 1, "R01": 2}
    assert len(references["url_to_unified_index"]) == 2
    manuscript, mapping, _ = _numbered_manuscript("结论[R03,R01,R03]", sources)
    assert "结论[1][2][1]" in manuscript
    assert mapping == {"R03": 1, "R01": 2}


def test_metrics_and_blind_mapping_are_deterministic() -> None:
    metrics = document_metrics("# 标题\n\n第一句[1]。第二句[2]。\n\n# 参考文献\n\n1. x")
    assert metrics["citation_occurrences"] == 2
    assert metrics["unique_citations"] == 2
    pair, mapping = _blind_pair("候选", "基准", "0" * 64)
    assert pair["A"] == "候选"
    assert mapping == {"A": "candidate", "B": "baseline"}


def test_fixed_corpus_has_expected_count() -> None:
    raw = json.loads(CORPUS.read_text(encoding="utf-8"))
    assert raw["source_count"] == 21
    assert len(raw["sources"]) == 21


def test_blind_editor_markdown_parser() -> None:
    expected = ("研究聚焦与结构", "跨文献综合", "机制解释")
    text = "\n".join(
        f"### {name}\nWINNER: A\nGAP: 差距\nEVIDENCE: 依据\nRECOMMENDATION: 建议"
        for name in expected
    )
    parsed = _parse_editor_markdown(text, expected)
    assert [item["dimension"] for item in parsed] == list(expected)
    assert all(item["winner"] == "A" for item in parsed)


def test_revision_accepts_common_wrappers() -> None:
    sections = _long_sections()
    assert _sections({"revised_sections": sections}) == sections
    markdown = "# 标题\n\n" + "\n\n".join(
        f"## {heading}\n\n{body}" for heading, body in sections.items()
    )
    assert _sections({"revised_manuscript": markdown}) == sections
    numbered = {
        f"{index}. {heading}": {"heading": f"第{index}章：{heading}", "content": body}
        for index, (heading, body) in enumerate(sections.items(), start=1)
    }
    assert _sections({"sections": numbered}) == sections
    wrapped_markdown = json.dumps({"title": "标题", "sections": sections}, ensure_ascii=False)
    assert _sections({"answer": wrapped_markdown}) == sections
