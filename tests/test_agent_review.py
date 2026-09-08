from __future__ import annotations

import json
from pathlib import Path

from autoresearch.agent_review import (
    AgentReviewService,
    ScientificReviewSkillLoader,
    _blind_pair,
    _numbered_manuscript,
    _numeric_tokens,
    _parse_editor_markdown,
    _sections,
    _validate_grounding,
    document_metrics,
)
from autoresearch.contracts import ResearchContextMemory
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
HEADINGS = ["摘要", "问题与范围", "证据之间的关系", "关键争议", "未来方向", "结论"]


class FakeLLM:
    def __init__(self, *, concepts: list[str], omit_context_terms: bool = False):
        self.concepts = concepts
        self.omit_context_terms = omit_context_terms
        self.calls = 0
        self.users: list[str] = []

    def complete_json_result(
        self, *, system: str, user: str, max_tokens: int | None = None
    ) -> LLMJsonResult:
        assert "scientific-review" in system
        assert max_tokens is not None
        self.users.append(user)
        stage = self.calls
        self.calls += 1
        if stage == 0:
            data: dict[str, object] = {
                "central_question": "不同证据在什么边界条件下共同解释本主题的核心问题？",
                "working_thesis": "跨来源比较能够识别稳定关系、条件依赖关系与尚未闭合的解释链。",
                "concepts": [
                    {"name": name, "aliases": [], "source_ids": [f"R{index:02d}"]}
                    for index, name in enumerate(self.concepts, start=1)
                ],
                "comparison_axes": ["研究对象", "方法与边界条件", "证据强度"],
                "section_headings": HEADINGS,
                "terminology": {name: name for name in self.concepts},
                "evidence_boundary": (
                    "事实依据限于所列公开摘要，综合关系不是本流程新产生的实验结果。"
                ),
            }
        else:
            citations = "".join(f"[R{index:02d}]" for index in range(1, 16))
            concepts = "、".join([] if self.omit_context_terms else self.concepts)
            paragraph = (
                f"围绕{concepts}，不同研究提供了可比较但不能简单合并的证据。"
                "相同现象在研究对象、方法选择与边界条件变化后可能指向不同解释，因此正文"
                "需要同时辨认共识、分歧及其条件来源。跨来源综合的价值不在罗列结论，而在于"
                "说明哪些关系稳定、哪些关系依赖条件，以及现有证据尚未连接的环节。" + citations
            )
            sections = {heading: paragraph * 6 for heading in HEADINGS}
            data = {"title": "动态情境记忆驱动的测试综述", "sections": sections}
        return LLMJsonResult(
            data=data, model="managed-test-model", provider="test", receipts=[{"id": stage}]
        )


def test_review_skill_is_generic_bundled_and_hashed() -> None:
    status = ScientificReviewSkillLoader.safe_status()
    assert status["available"] is True
    assert status["version"] == "2.0.0"
    text = ScientificReviewSkillLoader.load().text.casefold()
    for forbidden in ("molecular dynamics", "ductile fracture", "fcc", "bcc", "位错", "孔洞"):
        assert forbidden not in text


def test_writer_builds_context_memory_before_plan_and_prose() -> None:
    fake = FakeLLM(concepts=["载荷路径", "缺陷演化", "跨尺度映射"])
    service = AgentReviewService(fake)  # type: ignore[arg-type]
    result = service.generate(
        CORPUS,
        project_id="demo",
        topic="金属断裂机理综述",
        objective="形成跨文献机制综合",
        language="zh-CN",
        audience="科研读者",
        writing_constraints=[],
    )
    assert result["grounding"]["status"] == "pass"
    assert result["quality"]["status"] == "pass"
    assert result["context_memory"]["section_headings"] == HEADINGS
    assert "working memory" in fake.users[0]


def test_same_service_starts_unrelated_topic_without_domain_switch() -> None:
    fake = FakeLLM(concepts=["可复现构建", "来源证明", "依赖闭包"])
    result = AgentReviewService(fake).generate(  # type: ignore[arg-type]
        CORPUS,
        project_id="demo",
        topic="软件供应链中的可复现构建证据",
        objective="解释证据机制及其适用边界",
        language="zh-CN",
        audience="软件工程科研读者",
        writing_constraints=["比较不同证明机制"],
    )
    assert result["context_memory"]["topic"] == "软件供应链中的可复现构建证据"
    assert "可复现构建" in result["manuscript"]
    assert "Follow any length requirement in writing_constraints" in fake.users[1]
    assert "Target at least 5000 content characters" not in fake.users[1]
    assert fake.calls == 3


def test_context_exact_term_coverage_is_diagnostic_not_a_control_gate() -> None:
    fake = FakeLLM(concepts=["情境甲", "情境乙", "情境丙"], omit_context_terms=True)
    result = AgentReviewService(fake).generate(  # type: ignore[arg-type]
        CORPUS,
        project_id="demo",
        topic="跨领域覆盖修订测试",
        objective="验证遗漏概念的通用修订",
        language="zh-CN",
        audience="科研读者",
        writing_constraints=["正文保持简短"],
    )
    assert fake.calls == 3
    assert result["coverage_repair"] is None
    assert result["quality"]["status"] == "pass"
    assert result["quality"]["context_coverage_status"] == ("diagnostic_low_exact_term_coverage")


def test_unknown_citation_and_outside_number_fail_closed() -> None:
    sources = load_review_corpus(CORPUS)
    report = _validate_grounding("证据关系[R99]，并报告 999999 个样本。" * 400, sources)
    assert "unknown_source_ids" in report["failures"]
    assert "numbers_outside_source_corpus" in report["failures"]


def test_numeric_tokens_normalize_thousands_separators() -> None:
    assert _numeric_tokens("2,702 项中有 1,921 项，占 71.1%。") == {
        "2702",
        "1921",
        "71.1",
    }
    assert _numeric_tokens("证据来自 R01、R04 与 R01–R08。") == set()


def test_citations_are_renumbered_by_first_use() -> None:
    sources = load_review_corpus(CORPUS)
    manuscript, mapping, references = _numbered_manuscript("结论[R03][R01][R03]", sources)
    assert "结论[1][2][1]" in manuscript
    assert mapping == {"R03": 1, "R01": 2}
    assert len(references["url_to_unified_index"]) == 2


def test_metrics_and_blind_mapping_are_deterministic() -> None:
    metrics = document_metrics("# 标题\n\n第一句[1]。第二句[2]。\n\n# 参考文献\n\n1. x")
    assert metrics["citation_occurrences"] == 2
    pair, mapping = _blind_pair("候选", "基准", "0" * 64)
    assert pair["A"] == "候选"
    assert mapping == {"A": "candidate", "B": "baseline"}


def test_blind_editor_markdown_parser() -> None:
    expected = ("研究聚焦与结构", "跨文献综合", "机制解释")
    text = "\n".join(
        f"### {name}\nWINNER: A\nGAP: 差距\nEVIDENCE: 依据\nRECOMMENDATION: 建议"
        for name in expected
    )
    assert [item["dimension"] for item in _parse_editor_markdown(text, expected)] == list(expected)


def test_revision_accepts_common_wrappers_with_dynamic_headings() -> None:
    sections = {heading: "正文" for heading in HEADINGS}
    assert _sections({"revised_sections": sections}, HEADINGS) == sections
    markdown = "# 标题\n\n" + "\n\n".join(f"## {key}\n\n{value}" for key, value in sections.items())
    assert _sections({"revised_manuscript": markdown}, HEADINGS) == sections
    assert (
        _sections({"answer": json.dumps({"sections": sections}, ensure_ascii=False)}, HEADINGS)
        == sections
    )


def test_context_memory_flattens_common_terminology_wrapper() -> None:
    memory = ResearchContextMemory(
        project_id="demo",
        topic="跨领域主题",
        objective="形成简短综述",
        language="zh-CN",
        audience="科研读者",
        central_question="不同证据如何共同解释这个跨领域问题？",
        working_thesis="情境记忆应当综合当前证据，而不是选择预置领域包。",
        concepts=[
            {"name": f"概念{index}", "source_ids": [f"R{index:02d}"]} for index in range(1, 4)
        ],
        comparison_axes=["对象", "方法"],
        section_headings=HEADINGS,
        terminology={"canonical": {"可复现构建": "reproducible builds"}},
        evidence_boundary="事实依据仅限当前公开摘要语料，不扩展到未提供全文。",
        corpus_sha256="0" * 64,
        request_sha256="1" * 64,
    )
    assert memory.terminology == {"可复现构建": "reproducible builds"}
