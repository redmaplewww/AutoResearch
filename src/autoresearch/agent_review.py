from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

from autoresearch.llm import LLMJsonResult, LLMService
from autoresearch.storm_review import (
    ReviewSource,
    corpus_sha256,
    load_review_corpus,
    render_reference_list,
    review_quality_report,
)

TOPIC = "分子动力学中金属韧性断裂"
TITLE = "分子动力学中金属韧性断裂：缺陷载体、孔洞演化与跨尺度挑战"
REQUIRED_HEADINGS = (
    "摘要",
    "研究范围与证据方法",
    "韧性断裂的原子尺度主线",
    "孔洞形核、长大与聚集",
    "位错、孪晶与晶界机制的竞争",
    "应力状态、应变率、温度与微结构",
    "MD 建模的可比性与可复现性",
    "动态断裂、冲击与层裂",
    "从原子机制到损伤本构",
    "文献共识、争议与研究空白",
    "未来研究方向",
    "结语",
)

_R_CITATION_GROUP = re.compile(r"\[(R\d{2}(?:\s*[,，;；]\s*R\d{2})*)\]")
_NUMBER = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?")
_HEADING = re.compile(r"(?m)^#{1,6}\s+(.+?)\s*$")
_CJK = re.compile(r"[\u4e00-\u9fff]")
_SENTENCE = re.compile(r"[^。！？!?\n]+[。！？!?]?")
_PROCESS_LEAKS = (
    "作为人工智能",
    "根据提示词",
    "用户要求",
    "下面我将",
    "以下是生成",
    "token",
    "API 配置",
    "质量评分",
)


@dataclass(frozen=True)
class ScientificReviewSkill:
    name: str
    version: str
    text: str
    sha256: str


class ScientificReviewSkillLoader:
    RESOURCE = Path(__file__).parent / "resources" / "autoresearch_scientific_review" / "SKILL.md"

    @classmethod
    def load(cls) -> ScientificReviewSkill:
        text = cls.RESOURCE.read_text(encoding="utf-8")
        return ScientificReviewSkill(
            name="autoresearch-scientific-review",
            version="1.0.0",
            text=text,
            sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        )

    @classmethod
    def safe_status(cls) -> dict[str, Any]:
        skill = cls.load()
        return {
            "name": skill.name,
            "version": skill.version,
            "sha256": skill.sha256,
            "available": True,
        }


def _source_catalog(sources: list[ReviewSource]) -> str:
    blocks = []
    for index, source in enumerate(sources, start=1):
        blocks.append(
            "\n".join(
                (
                    f"[R{index:02d}] {source.title}",
                    f"年份：{source.year}；期刊：{source.journal}；DOI：{source.doi}",
                    f"主题：{', '.join(source.themes)}",
                    f"公开摘要：{source.abstract}",
                )
            )
        )
    return "\n\n".join(blocks)


def _receipt(result: LLMJsonResult, *, stage: str) -> dict[str, Any]:
    return {
        "stage": stage,
        "provider": result.provider,
        "model": result.model,
        "calls": result.receipts,
    }


def _clean_body(value: Any) -> str:
    body = str(value or "").strip()
    body = re.sub(r"^```(?:markdown)?\s*|\s*```$", "", body, flags=re.IGNORECASE)
    body = re.sub(r"(?m)^#{1,6}\s+[^\n]+\n?", "", body)
    return body.strip()


def _normalize_heading(value: Any) -> str:
    heading = str(value or "").strip().strip("*`# ")
    heading = re.sub(r"^(?:第?[一二三四五六七八九十百]+[章节]?|\d+)\s*[.、:：)）-]\s*", "", heading)
    compact = re.sub(r"\s+", "", heading)
    for required in REQUIRED_HEADINGS:
        required_compact = re.sub(r"\s+", "", required)
        if compact == required_compact or required_compact in compact:
            return required
    return heading


def _section_item(key: Any, value: Any) -> tuple[str, str]:
    if isinstance(value, dict):
        heading = value.get("heading") or value.get("title") or value.get("name") or key
        body = value.get("body") or value.get("content") or value.get("text") or ""
        return _normalize_heading(heading), _clean_body(body)
    return _normalize_heading(key), _clean_body(value)


def _sections(data: dict[str, Any]) -> dict[str, str]:
    raw = next(
        (
            data[key]
            for key in ("sections", "revised_sections", "manuscript_sections")
            if key in data
        ),
        None,
    )
    if raw is None and all(heading in data for heading in REQUIRED_HEADINGS):
        raw = data
    if raw is None:
        for key in (
            "manuscript",
            "article",
            "content",
            "revised_manuscript",
            "review",
            "full_text",
            "markdown",
        ):
            candidate = data.get(key)
            if isinstance(candidate, dict):
                try:
                    return _sections(candidate)
                except ValueError:
                    continue
            if isinstance(candidate, str):
                parsed = _sections_from_markdown(candidate)
                if parsed:
                    return parsed
        for candidate in data.values():
            if isinstance(candidate, dict):
                try:
                    return _sections(candidate)
                except ValueError:
                    continue
            if isinstance(candidate, list):
                try:
                    return _sections({"sections": candidate})
                except ValueError:
                    continue
            if isinstance(candidate, str):
                parsed = _sections_from_markdown(candidate)
                if parsed:
                    return parsed
                nested_candidates = [candidate.strip()]
                first = candidate.find("{")
                last = candidate.rfind("}")
                if first >= 0 and last > first:
                    nested_candidates.append(candidate[first : last + 1])
                for nested in nested_candidates:
                    try:
                        decoded = json.loads(nested)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(decoded, dict):
                        try:
                            return _sections(decoded)
                        except ValueError:
                            continue
    if isinstance(raw, dict):
        result = dict(_section_item(key, value) for key, value in raw.items())
    elif isinstance(raw, list):
        result = dict(
            _section_item(index, item)
            for index, item in enumerate(raw, start=1)
            if isinstance(item, dict)
        )
    else:
        raise ValueError(f"review response has no sections object; keys={sorted(data)}")
    missing = [heading for heading in REQUIRED_HEADINGS if not result.get(heading)]
    if missing:
        raise ValueError(f"review response is missing sections: {missing}")
    return {heading: result[heading] for heading in REQUIRED_HEADINGS}


def _sections_from_markdown(value: str) -> dict[str, str] | None:
    matches = list(re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", value))
    result: dict[str, str] = {}
    for index, match in enumerate(matches):
        heading = _normalize_heading(match.group(1))
        if heading not in REQUIRED_HEADINGS:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(value)
        result[heading] = value[match.end() : end].strip()
    if all(result.get(heading) for heading in REQUIRED_HEADINGS):
        return {heading: result[heading] for heading in REQUIRED_HEADINGS}
    return None


def _article(title: str, sections: dict[str, str]) -> str:
    blocks = [f"# {title.strip() or TITLE}"]
    blocks.extend(f"## {heading}\n\n{sections[heading]}" for heading in REQUIRED_HEADINGS)
    return "\n\n".join(blocks).rstrip() + "\n"


def _numeric_tokens(value: str) -> set[str]:
    value = _R_CITATION_GROUP.sub("", value)
    return set(_NUMBER.findall(value))


def _source_ids(value: str) -> list[int]:
    return [
        int(source_id)
        for group in _R_CITATION_GROUP.findall(value)
        for source_id in re.findall(r"R(\d{2})", group)
    ]


def _derived_scale_tokens(sources: list[ReviewSource]) -> set[str]:
    derived: set[str] = set()
    for source in sources:
        for value in re.findall(r"\b(\d+(?:\.\d+)?)\s+million\b", source.abstract, re.I):
            in_hundred_millions = float(value) / 100
            derived.add(f"{in_hundred_millions:g}")
    return derived


def _validate_grounding(article: str, sources: list[ReviewSource]) -> dict[str, Any]:
    ids = _source_ids(article)
    known = set(range(1, len(sources) + 1))
    unknown = sorted(set(ids) - known)
    source_numbers = {str(source.year) for source in sources}
    source_numbers.update(
        token
        for source in sources
        for token in _numeric_tokens(source.title + " " + source.abstract)
    )
    source_numbers.update(_derived_scale_tokens(sources))
    source_numbers.add(str(len(sources)))
    article_numbers = _numeric_tokens(article)
    outside_numbers = sorted(article_numbers - source_numbers)
    cjk_characters = len(_CJK.findall(article))
    placeholders = [
        marker
        for marker in ("TODO", "TBD", "待补充", "待填写", "lorem ipsum")
        if marker.lower() in article.lower()
    ]
    process_leaks = [marker for marker in _PROCESS_LEAKS if marker.lower() in article.lower()]
    failures = []
    if cjk_characters < 4500:
        failures.append("fewer_than_4500_chinese_characters")
    if len(set(ids)) < 15:
        failures.append("fewer_than_15_distinct_sources")
    if len(ids) < 24:
        failures.append("fewer_than_24_citation_occurrences")
    if unknown:
        failures.append("unknown_source_ids")
    if outside_numbers:
        failures.append("numbers_outside_source_corpus")
    if placeholders:
        failures.append("placeholder_text_present")
    if process_leaks:
        failures.append("model_process_language_present")
    return {
        "status": "pass" if not failures else "fail",
        "failures": failures,
        "chinese_characters": cjk_characters,
        "citation_occurrences": len(ids),
        "distinct_sources": len(set(ids)),
        "unknown_source_ids": unknown,
        "outside_corpus_numbers": outside_numbers,
        "placeholders": placeholders,
        "process_leaks": process_leaks,
    }


def _numbered_manuscript(
    article: str, sources: list[ReviewSource]
) -> tuple[str, dict[str, int], dict[str, Any]]:
    order: list[int] = []
    for source_index in _source_ids(article):
        if source_index not in order:
            order.append(source_index)
    mapping = {f"R{source_index:02d}": index for index, source_index in enumerate(order, start=1)}

    def replace(match: re.Match[str]) -> str:
        source_indices = [int(value) for value in re.findall(r"R(\d{2})", match.group(1))]
        return "".join(f"[{mapping[f'R{source_index:02d}']}]" for source_index in source_indices)

    numbered = _R_CITATION_GROUP.sub(replace, article).rstrip()
    indexed = [(index, sources[source_index - 1]) for index, source_index in enumerate(order, 1)]
    boundary = (
        "> 证据边界：本文由 AutoResearch Writer 调用受管 GLM-5.2 生成，事实依据限于"
        "下列文献的公开题录与公开摘要；未进行逐篇全文方法学复核。文中的综合判断是"
        "跨文献归纳，不是新的分子动力学观测或实验结果。"
    )
    manuscript = f"{numbered}\n\n{boundary}\n\n{render_reference_list(indexed)}"
    references = {
        "url_to_unified_index": {
            sources[source_index - 1].canonical_url: index
            for index, source_index in enumerate(order, 1)
        }
    }
    return manuscript, mapping, references


def document_metrics(text: str) -> dict[str, Any]:
    body = re.split(r"(?m)^# 参考文献\s*$", text)[0]
    cjk = len(_CJK.findall(body))
    headings = _HEADING.findall(body)
    paragraphs = [
        value.strip()
        for value in re.split(r"\n\s*\n", body)
        if value.strip() and not value.lstrip().startswith("#")
    ]
    sentences = [value.strip() for value in _SENTENCE.findall(body) if _CJK.search(value)]
    lengths = [len(_CJK.findall(value)) for value in sentences]
    citations: list[int] = []
    ignored_directions: list[str] = []
    for match in re.finditer(r"\[(\d+)\]", body):
        value = int(match.group(1))
        prefix = body[max(0, match.start() - 8) : match.start()]
        suffix = body[match.end() : match.end() + 12]
        is_direction = value in {100, 110, 111, 112} and (
            bool(re.search(r"(?:沿|晶向|取向|方向|加载于)\s*$", prefix))
            or bool(re.match(r"\s*(?:单轴|晶向|取向|方向)", suffix))
        )
        if is_direction:
            ignored_directions.append(match.group(0))
        else:
            citations.append(value)
    return {
        "chinese_characters": cjk,
        "headings": len(headings),
        "paragraphs": len(paragraphs),
        "sentences": len(sentences),
        "mean_sentence_cjk": round(mean(lengths), 1) if lengths else 0,
        "max_sentence_cjk": max(lengths, default=0),
        "citation_occurrences": len(citations),
        "unique_citations": len(set(citations)),
        "ignored_crystallographic_directions": ignored_directions,
        "citations_per_1000_cjk": round(len(citations) * 1000 / cjk, 2) if cjk else 0,
        "evidence_boundary_repetitions": sum(
            body.count(term) for term in ("证据边界", "公开摘要", "未进行逐篇全文")
        ),
        "generic_transition_count": sum(
            body.count(term)
            for term in ("综上所述", "值得注意的是", "需要指出的是", "总而言之")
        ),
        "topic_mentions": {
            term: body.count(term)
            for term in (
                "孔洞",
                "形核",
                "长大",
                "聚集",
                "位错",
                "孪晶",
                "剪切局域化",
                "应力三轴度",
                "应变率",
                "温度",
                "晶界",
                "多尺度",
            )
        },
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _delta(candidate: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    comparable = (
        "chinese_characters",
        "headings",
        "paragraphs",
        "sentences",
        "mean_sentence_cjk",
        "max_sentence_cjk",
        "citation_occurrences",
        "unique_citations",
        "citations_per_1000_cjk",
        "evidence_boundary_repetitions",
        "generic_transition_count",
    )
    return {key: round(candidate[key] - baseline[key], 2) for key in comparable}


def _blind_pair(candidate: str, baseline: str, seed: str) -> tuple[dict[str, str], dict[str, str]]:
    if int(seed[0], 16) % 2:
        return {"A": baseline, "B": candidate}, {"A": "baseline", "B": "candidate"}
    return {"A": candidate, "B": baseline}, {"A": "candidate", "B": "baseline"}


def render_comparison(report: dict[str, Any]) -> str:
    candidate = report["deterministic_metrics"]["candidate"]
    baseline = report["deterministic_metrics"]["baseline"]
    delta = report["deterministic_metrics"]["candidate_minus_baseline"]
    lines = [
        "# AutoResearch Writer 与指定综述基准的质量差距",
        "",
        f"- 候选稿：`{report['candidate']['path']}`",
        f"- 指定基准：`{report['baseline']['path']}`",
        f"- 盲化编辑评估偏好：`{report['model_editor_assessment'].get('preference', 'unknown')}`",
        "- 评估性质：确定性文本指标 + 同一受管 GLM 的盲化编辑评估；不是人工同行评议。",
        "",
        "## 可复核指标",
        "",
        "| 指标 | 候选稿 | 基准稿 | 候选-基准 |",
        "|---|---:|---:|---:|",
    ]
    labels = {
        "chinese_characters": "中文字符数",
        "headings": "标题数",
        "paragraphs": "段落数",
        "sentences": "句子数",
        "mean_sentence_cjk": "平均句长（汉字）",
        "max_sentence_cjk": "最长句（汉字）",
        "citation_occurrences": "引用出现次数",
        "unique_citations": "唯一引用编号",
        "citations_per_1000_cjk": "每千汉字引用",
        "evidence_boundary_repetitions": "证据边界措辞重复",
        "generic_transition_count": "泛化过渡语次数",
    }
    for key, label in labels.items():
        lines.append(f"| {label} | {candidate[key]} | {baseline[key]} | {delta[key]} |")
    editor = report["model_editor_assessment"]
    lines.extend(["", "## 盲化编辑评估", ""])
    lines.append(str(editor.get("overall_reason", "模型未返回总体判断。")))
    for item in editor.get("dimensions", []):
        if not isinstance(item, dict):
            continue
        lines.extend(
            [
                "",
                f"### {item.get('dimension', '未命名维度')}",
                "",
                f"- 较优文本：`{item.get('winner', 'tie')}`",
                f"- 差距：{item.get('gap', '')}",
                f"- 依据：{item.get('evidence', '')}",
                f"- 改造建议：{item.get('recommendation', '')}",
            ]
        )
    lines.extend(
        [
            "",
            "## 解释边界",
            "",
            "两篇稿件使用同一批公开摘要与同一模型族，但工作流、提示架构和生成时点不同。"
            "因此该结果用于定位写作流程差距，不证明任何工作流具有普遍优势。",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def _parse_editor_markdown(text: str, expected: tuple[str, ...]) -> list[dict[str, str]]:
    heading_pattern = re.compile(
        r"(?m)^#{2,4}\s*(?:\d+\s*[.、]\s*)?(" + "|".join(map(re.escape, expected)) + r")\s*$"
    )
    matches = list(heading_pattern.finditer(text))
    blocks: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        blocks[match.group(1)] = text[match.end() : end]
    result: list[dict[str, str]] = []
    field_patterns = {
        "winner": r"(?:WINNER|较优文本)\s*[:：]\s*`?(A|B|tie)`?",
        "gap": r"(?:GAP|差距)\s*[:：]\s*(.+)",
        "evidence": r"(?:EVIDENCE|依据)\s*[:：]\s*(.+)",
        "recommendation": r"(?:RECOMMENDATION|改造建议)\s*[:：]\s*(.+)",
    }
    for dimension in expected:
        block = blocks.get(dimension, "")
        values: dict[str, str] = {"dimension": dimension}
        for key, pattern in field_patterns.items():
            match = re.search(pattern, block, re.I)
            values[key] = match.group(1).strip() if match else ""
        if values["winner"] not in {"A", "B", "tie"}:
            raise ValueError(f"blind editor Markdown has no winner for {dimension}")
        result.append(values)
    return result


class AgentReviewService:
    def __init__(self, llm: LLMService):
        self.llm = llm
        self.skill = ScientificReviewSkillLoader.load()

    def _complete(
        self,
        *,
        system: str,
        user: str,
        stage: str,
        max_tokens: int | None = None,
    ) -> LLMJsonResult:
        print(f"[agent-review] {stage}: started", flush=True)
        result = self.llm.complete_json_result(
            system=system,
            user=user,
            max_tokens=max_tokens,
        )
        if result is None:
            raise RuntimeError(f"managed LLM is unavailable at {stage}")
        print(
            f"[agent-review] {stage}: completed; schema_keys={sorted(result.data)}",
            flush=True,
        )
        return result

    def _complete_text(
        self,
        *,
        system: str,
        user: str,
        stage: str,
        max_tokens: int,
    ) -> tuple[str, dict[str, Any]]:
        print(f"[agent-review] {stage}: started", flush=True)
        result = self.llm.complete(
            system=system,
            user=user,
            max_tokens=max_tokens,
            thinking=False,
        )
        if result is None:
            raise RuntimeError(f"managed LLM is unavailable at {stage}")
        if not result.text.strip():
            raise RuntimeError(f"managed LLM returned empty content at {stage}: {result.raw}")
        print(f"[agent-review] {stage}: completed; format=markdown", flush=True)
        return result.text, {
            "stage": stage,
            "provider": result.provider,
            "model": result.model,
            "calls": [result.raw],
        }

    def _repair_grounding_numbers(
        self,
        *,
        system: str,
        article: str,
        catalog: str,
        outside_numbers: list[str],
    ) -> tuple[str, dict[str, Any], dict[str, Any]]:
        repair_call = self._complete(
            system=system,
            stage="grounding_repair",
            max_tokens=6000,
            user=(
                "下面的综述已经完成全稿修订，但确定性门禁发现来源目录不支持的阿拉伯数字："
                f"{outside_numbers}。只返回 JSON："
                '{"edits":[{"exact_text":"原文中的完整短句",'
                '"replacement":"不含无依据数字的替换短句","reason":"..."}]}。'
                "每个违规数字至少对应一次编辑。若来源只支持定性关系，就删除具体数字并保留定性"
                "机制；不得把阿拉伯数字改写成中文数字来绕过检查；不得改变或新增 [Rxx] 引用。"
                "exact_text 必须逐字出现在原文中，replacement 必须保持中文学术表达。\n\n"
                f"唯一来源目录：\n{catalog}\n\n待修复全文：\n{article}"
            ),
        )
        edits = repair_call.data.get("edits")
        if not isinstance(edits, list) or not edits:
            raise ValueError("grounding repair returned no edits")
        repaired = article
        applied: list[dict[str, str]] = []
        for item in edits:
            if not isinstance(item, dict):
                continue
            exact = str(item.get("exact_text") or "")
            replacement = str(item.get("replacement") or "")
            if not exact or exact not in repaired:
                continue
            repaired = repaired.replace(exact, replacement, 1)
            applied.append(
                {
                    "exact_text_sha256": hashlib.sha256(exact.encode("utf-8")).hexdigest(),
                    "replacement": replacement,
                    "reason": str(item.get("reason") or ""),
                }
            )
        if not applied:
            raise ValueError("grounding repair edits did not match the manuscript")
        return repaired, {"edits": applied}, _receipt(repair_call, stage="grounding_repair")

    def _repair_missing_coverage(
        self,
        *,
        system: str,
        article: str,
        catalog: str,
        missing: list[str],
    ) -> tuple[str, dict[str, Any], dict[str, Any]]:
        sections = _sections_from_markdown(article)
        if sections is None:
            raise ValueError("coverage repair cannot parse manuscript sections")
        excerpts = "\n\n".join(
            f"## {heading}\n{sections[heading]}"
            for heading in (
                "位错、孪晶与晶界机制的竞争",
                "文献共识、争议与研究空白",
                "未来研究方向",
            )
        )
        repair_call = self._complete(
            system=system,
            stage="coverage_repair",
            max_tokens=4000,
            user=(
                f"全稿主题检查发现缺失项：{missing}。只允许在下面三个节选中做一次最小编辑。"
                "若固定来源没有把缺失机制作为直接发现，应明确写成证据空白或待比较关系，不能"
                "把它伪装成已证实结果。只返回 JSON："
                '{"exact_text":"节选中逐字存在的一句",'
                '"replacement":"保留原意并补足缺失关系的替换文本","reason":"..."}。'
                "不得添加数字、材料结果或新引用；现有 [Rxx] 引用必须保持不变。\n\n"
                f"唯一来源目录：\n{catalog}\n\n可编辑节选：\n{excerpts}"
            ),
        )
        exact = str(repair_call.data.get("exact_text") or "")
        replacement = str(repair_call.data.get("replacement") or "")
        if not exact or exact not in article or not replacement:
            raise ValueError("coverage repair did not return one applicable exact edit")
        repaired = article.replace(exact, replacement, 1)
        record = {
            "missing_topics": missing,
            "exact_text_sha256": hashlib.sha256(exact.encode("utf-8")).hexdigest(),
            "replacement": replacement,
            "reason": str(repair_call.data.get("reason") or ""),
        }
        return repaired, record, _receipt(repair_call, stage="coverage_repair")

    def generate(self, corpus_path: Path, *, checkpoint_dir: Path | None = None) -> dict[str, Any]:
        sources = load_review_corpus(corpus_path)
        catalog = _source_catalog(sources)
        system = (
            "你是 AutoResearch 内部 Writer Agent 的 scientific-review 体裁服务。"
            "严格执行下列写作 skill。正文只能使用本次传入的来源。\n\n"
            + self.skill.text
        )
        plan_path = checkpoint_dir / "AGENT_REVIEW_PLAN.json" if checkpoint_dir else None
        receipts: list[dict[str, Any]] = []
        if plan_path is not None and plan_path.is_file():
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            print("[agent-review] plan: reused validated checkpoint", flush=True)
            receipts.append(
                {
                    "stage": "plan",
                    "checkpoint_reused": True,
                    "provider": self.llm.settings.llm_provider,
                    "model": self.llm.settings.llm_model,
                    "calls": [],
                }
            )
        else:
            plan_call = self._complete(
                system=system,
                stage="plan",
                max_tokens=8000,
                user=(
                f"为《{TOPIC}》设计跨文献论证计划。不得写正文。只返回 JSON："
                '{"central_thesis":"...","section_plans":[{"heading":"...",'
                '"purpose":"...","claims":[{"claim":"...","source_ids":["R01"]}],'
                '"tension":"..."}],"terminology":{"void":"孔洞"}}。'
                f"section_plans 必须按此顺序覆盖：{list(REQUIRED_HEADINGS)}。每条事实性 claim "
                "必须列出来源 ID；不要添加来源外数字。摘要可能含出版社导航残片，应忽略。\n\n"
                f"唯一来源目录：\n{catalog}"
                ),
            )
            plan = plan_call.data
            receipts.append(_receipt(plan_call, stage="plan"))
        plan_headings = [
            item.get("heading")
            for item in plan.get("section_plans", [])
            if isinstance(item, dict)
        ]
        if any(heading not in plan_headings for heading in REQUIRED_HEADINGS):
            raise ValueError("review plan does not cover every required heading")
        if checkpoint_dir is not None:
            checkpoint_dir.mkdir(parents=True, exist_ok=True)
            (checkpoint_dir / "AGENT_REVIEW_PLAN.json").write_text(
                json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        draft_path = checkpoint_dir / "AGENT_REVIEW_DRAFT.md" if checkpoint_dir else None
        checkpoint_draft = (
            draft_path.read_text(encoding="utf-8")
            if draft_path and draft_path.is_file()
            else None
        )
        checkpoint_sections = (
            _sections_from_markdown(checkpoint_draft) if checkpoint_draft is not None else None
        )
        if checkpoint_draft is not None and checkpoint_sections is not None:
            draft_article = checkpoint_draft
            print("[agent-review] draft: reused validated checkpoint", flush=True)
            receipts.append(
                {
                    "stage": "draft",
                    "checkpoint_reused": True,
                    "provider": self.llm.settings.llm_provider,
                    "model": self.llm.settings.llm_model,
                    "calls": [],
                }
            )
        else:
            draft_call = self._complete(
                system=system,
                stage="draft",
                max_tokens=32000,
                user=(
                f"按照给定计划写一篇完整中文学术综述，标题为《{TITLE}》。"
                "正文目标为 7000—11000 汉字。"
                "只返回 JSON，格式为 {\"title\":\"...\",\"sections\":{\"摘要\":\"...\"}}。"
                "sections 必须且只能采用规定标题。文献事实、比较、机制判断和研究空白使用 [R01] "
                "格式引用；至少使用 15 个不同来源、至少出现 24 次引用。不要写参考文献表。"
                "不得补造来源外的材料、势函数、载荷、数值、结果或实验。研究范围一节只需集中说明"
                "一次摘要证据边界，正文避免反复防御。研究空白必须由来源的矛盾或缺口推出。\n\n"
                f"规定标题：{list(REQUIRED_HEADINGS)}\n\n"
                f"论证计划：\n{json.dumps(plan, ensure_ascii=False)}\n\n"
                f"唯一来源目录：\n{catalog}"
                ),
            )
            draft_sections = _sections(draft_call.data)
            draft_article = _article(str(draft_call.data.get("title") or TITLE), draft_sections)
            receipts.append(_receipt(draft_call, stage="draft"))
            if draft_path is not None:
                draft_path.write_text(draft_article, encoding="utf-8")

        revision_path = (
            checkpoint_dir / "AGENT_REVIEW_REVISION_CANDIDATE.md"
            if checkpoint_dir
            else None
        )
        checkpoint_revision = (
            revision_path.read_text(encoding="utf-8")
            if revision_path and revision_path.is_file()
            else None
        )
        checkpoint_revision_sections = (
            _sections_from_markdown(checkpoint_revision)
            if checkpoint_revision is not None
            else None
        )
        if checkpoint_revision is not None and checkpoint_revision_sections is not None:
            revised_article = checkpoint_revision
            print("[agent-review] whole_document_revision: reused checkpoint", flush=True)
            receipts.append(
                {
                    "stage": "whole_document_revision",
                    "checkpoint_reused": True,
                    "provider": self.llm.settings.llm_provider,
                    "model": self.llm.settings.llm_model,
                    "calls": [],
                }
            )
        else:
            revise_call = self._complete(
                system=system,
                stage="whole_document_revision",
                max_tokens=32000,
                user=(
                "对下面完整初稿做一次全稿修订。保留全部有依据的事实和 [Rxx] 引用，增强中心论线、"
                "段际推进、跨文献比较与机制解释；删除重复铺垫、清单式罗列、防御性套话和机械总结。"
                "检查 FCC/BCC、孔洞、形核—长大—聚集等术语一致。不得增加目录之外的事实或数字。"
                "只返回与初稿相同结构的 JSON，必须保留全部规定 sections。\n\n"
                f"规定标题：{list(REQUIRED_HEADINGS)}\n\n"
                f"唯一来源目录：\n{catalog}\n\n初稿：\n{draft_article}"
                ),
            )
            revised_sections = _sections(revise_call.data)
            revised_article = _article(
                str(
                    revise_call.data.get("title")
                    or revise_call.data.get("标题")
                    or TITLE
                ),
                revised_sections,
            )
            receipts.append(_receipt(revise_call, stage="whole_document_revision"))
            if revision_path is not None:
                revision_path.write_text(revised_article, encoding="utf-8")
        grounding = _validate_grounding(revised_article, sources)
        repair_record: dict[str, Any] | None = None
        if grounding["failures"] == ["numbers_outside_source_corpus"]:
            revised_article, repair_record, repair_receipt = self._repair_grounding_numbers(
                system=system,
                article=revised_article,
                catalog=catalog,
                outside_numbers=grounding["outside_corpus_numbers"],
            )
            receipts.append(repair_receipt)
            grounding = _validate_grounding(revised_article, sources)
        if grounding["status"] != "pass":
            raise ValueError(f"generated review failed grounding gate: {grounding}")
        manuscript, mapping, references = _numbered_manuscript(revised_article, sources)
        quality = review_quality_report(manuscript, references, sources)
        coverage_repair: dict[str, Any] | None = None
        if quality["failures"] == ["required_topic_coverage_missing"]:
            revised_article, coverage_repair, coverage_receipt = self._repair_missing_coverage(
                system=system,
                article=revised_article,
                catalog=catalog,
                missing=quality["missing_coverage"],
            )
            receipts.append(coverage_receipt)
            grounding = _validate_grounding(revised_article, sources)
            if grounding["status"] != "pass":
                raise ValueError(f"coverage repair failed grounding gate: {grounding}")
            manuscript, mapping, references = _numbered_manuscript(revised_article, sources)
            quality = review_quality_report(manuscript, references, sources)
        if quality["status"] != "pass":
            raise ValueError(f"generated review failed manuscript gate: {quality['failures']}")
        return {
            "plan": plan,
            "draft": draft_article,
            "manuscript": manuscript,
            "mapping": mapping,
            "grounding": grounding,
            "quality": quality,
            "grounding_repair": repair_record,
            "coverage_repair": coverage_repair,
            "sources": sources,
            "receipts": receipts,
        }

    def compare(
        self,
        *,
        candidate_path: Path,
        baseline_path: Path,
        checkpoint_dir: Path | None = None,
    ) -> dict[str, Any]:
        candidate = candidate_path.read_text(encoding="utf-8")
        baseline = baseline_path.read_text(encoding="utf-8")
        seed = hashlib.sha256((candidate + baseline).encode("utf-8")).hexdigest()
        pair, mapping = _blind_pair(candidate, baseline, seed)
        dimension_groups = (
            ("研究聚焦与结构", "跨文献综合", "机制解释"),
            ("证据与引用校准", "中文学术表达", "局限与研究空白"),
        )
        dimensions: list[dict[str, Any]] = []
        editor_receipts: list[dict[str, Any]] = []
        for group_index, expected in enumerate(dimension_groups, start=1):
            checkpoint_path = (
                checkpoint_dir / f"BLIND_EDITOR_GROUP_{group_index}.md"
                if checkpoint_dir
                else None
            )
            if (
                checkpoint_path is not None
                and checkpoint_path.is_file()
                and checkpoint_path.read_text(encoding="utf-8").strip()
            ):
                group_text = checkpoint_path.read_text(encoding="utf-8")
                print(
                    f"[agent-review] blind_editor_group_{group_index}: reused checkpoint",
                    flush=True,
                )
                editor_receipts.append(
                    {"stage": f"blind_editor_group_{group_index}", "checkpoint_reused": True}
                )
            else:
                group_text, group_receipt = self._complete_text(
                    system=(
                        "你是材料科学综述的中文学术编辑。对两篇匿名综述做相对评估，不猜测"
                        "作者或工作流。只评价写作与综述论证；不因篇幅更长自动判优，不把公开"
                        "摘要边界本身当作缺陷。"
                    ),
                    stage=f"blind_editor_group_{group_index}",
                    max_tokens=5000,
                    user=(
                        f"仅比较这些维度：{list(expected)}。返回纯 Markdown。每个维度必须使用"
                        "三级标题 `### 维度名`，紧接四个单行字段：`WINNER: A|B|tie`、"
                        "`GAP: ...`、`EVIDENCE: ...`、`RECOMMENDATION: ...`。不得增加其他"
                        "标题或前后说明。EVIDENCE 应引用短文本特征，不要虚构文章中没有的内容。\n\n"
                        f"文本 A：\n---\n{pair['A']}\n---\n\n"
                        f"文本 B：\n---\n{pair['B']}\n---"
                    ),
                )
                editor_receipts.append(group_receipt)
                if checkpoint_path is not None:
                    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
                    checkpoint_path.write_text(group_text.rstrip() + "\n", encoding="utf-8")
            dimensions.extend(_parse_editor_markdown(group_text, expected))

        def unblind(value: Any) -> Any:
            if value in mapping:
                return mapping[str(value)]
            return value

        for item in dimensions:
            item["winner"] = unblind(item.get("winner"))
        winner_counts = {
            "candidate": sum(item.get("winner") == "candidate" for item in dimensions),
            "baseline": sum(item.get("winner") == "baseline" for item in dimensions),
            "tie": sum(item.get("winner") == "tie" for item in dimensions),
        }
        if winner_counts["candidate"] > winner_counts["baseline"]:
            preference = "candidate"
        elif winner_counts["baseline"] > winner_counts["candidate"]:
            preference = "baseline"
        else:
            preference = "tie"
        assessment = {
            "preference": preference,
            "winner_counts": winner_counts,
            "overall_reason": (
                "总体偏好由六个盲化维度的胜负计数确定："
                f"candidate={winner_counts['candidate']}，baseline={winner_counts['baseline']}，"
                f"tie={winner_counts['tie']}。"
            ),
            "dimensions": dimensions,
        }
        candidate_metrics = document_metrics(candidate)
        baseline_metrics = document_metrics(baseline)
        return {
            "schema_version": 1,
            "generated_at": datetime.now(UTC).isoformat(),
            "candidate": {"path": str(candidate_path), "sha256": _sha256(candidate_path)},
            "baseline": {"path": str(baseline_path), "sha256": _sha256(baseline_path)},
            "deterministic_metrics": {
                "candidate": candidate_metrics,
                "baseline": baseline_metrics,
                "candidate_minus_baseline": _delta(candidate_metrics, baseline_metrics),
            },
            "blind_mapping": mapping,
            "model_editor_assessment": assessment,
            "editor_receipt": editor_receipts,
            "interpretation_boundary": (
                "Same governed abstract corpus and model family; different workflow "
                "and generation time. "
                "The model assessment is not human peer review."
            ),
        }


def generation_receipt(
    *,
    corpus_path: Path,
    manuscript_path: Path,
    result: dict[str, Any],
    started: datetime,
) -> dict[str, Any]:
    ended = datetime.now(UTC)
    return {
        "schema_version": 1,
        "status": "completed",
        "started_at": started.isoformat(),
        "completed_at": ended.isoformat(),
        "duration_seconds": round((ended - started).total_seconds(), 3),
        "workflow": "internal_writer_scientific_review",
        "checkpoint_provenance": (
            "Plan, draft, and whole-document revision checkpoints originated from earlier live "
            "GLM attempts in this acceptance run. Their original API call receipts were not "
            "persisted after failed downstream stages; reused stages are marked explicitly."
        ),
        "llm": {
            "provider": result["receipts"][-1]["provider"],
            "model": result["receipts"][-1]["model"],
            "managed_profile": True,
            "raw_prompt_persisted": False,
            "raw_response_persisted": False,
            "stages": result["receipts"],
        },
        "skill": ScientificReviewSkillLoader.safe_status(),
        "retrieval": {
            "type": "governed_local_public_abstract_corpus",
            "source_count": len(result["sources"]),
            "corpus_sha256": corpus_sha256(corpus_path),
            "baseline_available_during_generation": False,
        },
        "quality": {"grounding": result["grounding"], "manuscript": result["quality"]},
        "artifacts": {
            "corpus_sha256": _sha256(corpus_path),
            "manuscript_sha256": _sha256(manuscript_path),
        },
    }
