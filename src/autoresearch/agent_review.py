from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

from autoresearch.contracts import ContextConcept, ResearchContextMemory
from autoresearch.llm import LLMJsonResult, LLMService
from autoresearch.storm_review import (
    ReviewSource,
    corpus_sha256,
    load_review_corpus,
    render_reference_list,
)

_R_CITATION_GROUP = re.compile(r"\[(R\d{2}(?:\s*[,，;；]\s*R\d{2})*)\]")
_NUMBER = re.compile(r"(?<![A-Za-z0-9])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![A-Za-z0-9])")
_HEADING = re.compile(r"(?m)^#{1,6}\s+(.+?)\s*$")
_CJK = re.compile(r"[\u4e00-\u9fff]")
_SENTENCE = re.compile(r"[^。！？!?\n]+[。！？!?]?")
_PROCESS_LEAKS = (
    "作为人工智能",
    "根据提示词",
    "用户要求",
    "下面我将",
    "以下是生成",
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
            version="2.0.0",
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
    return "\n\n".join(
        "\n".join(
            (
                f"[R{index:02d}] {source.title}",
                f"Year: {source.year}; Journal: {source.journal}; DOI: {source.doi}",
                f"Themes: {', '.join(source.themes)}",
                f"Public abstract: {source.abstract}",
            )
        )
        for index, source in enumerate(sources, start=1)
    )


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
    return body.strip()


def _normalize_heading(value: Any, headings: tuple[str, ...] | list[str]) -> str:
    heading = str(value or "").strip().strip("*`# ")
    heading = re.sub(r"^(?:第?[一二三四五六七八九十百]+[章节]?|\d+)\s*[.、:：)）-]\s*", "", heading)
    compact = re.sub(r"\s+", "", heading).lower()
    for required in headings:
        required_compact = re.sub(r"\s+", "", required).lower()
        if compact == required_compact or required_compact in compact:
            return required
    return heading


def _section_item(key: Any, value: Any, headings: tuple[str, ...] | list[str]) -> tuple[str, str]:
    if isinstance(value, dict):
        heading = value.get("heading") or value.get("title") or value.get("name") or key
        body = value.get("body") or value.get("content") or value.get("text") or ""
        return _normalize_heading(heading, headings), _clean_body(body)
    return _normalize_heading(key, headings), _clean_body(value)


def _sections(
    data: dict[str, Any], headings: tuple[str, ...] | list[str] | None = None
) -> dict[str, str]:
    expected = tuple(headings or ())
    raw = next(
        (
            data[key]
            for key in ("sections", "revised_sections", "manuscript_sections")
            if key in data
        ),
        None,
    )
    if raw is None and expected and all(heading in data for heading in expected):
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
            "answer",
        ):
            candidate = data.get(key)
            if isinstance(candidate, dict):
                try:
                    return _sections(candidate, expected)
                except ValueError:
                    pass
            elif isinstance(candidate, str):
                parsed = _sections_from_markdown(candidate, expected)
                if parsed:
                    return parsed
                try:
                    decoded = json.loads(candidate)
                except json.JSONDecodeError:
                    decoded = None
                if isinstance(decoded, dict):
                    return _sections(decoded, expected)
    if isinstance(raw, dict):
        result = dict(_section_item(key, value, expected) for key, value in raw.items())
    elif isinstance(raw, list):
        result = dict(
            _section_item(index, item, expected)
            for index, item in enumerate(raw, start=1)
            if isinstance(item, dict)
        )
    else:
        raise ValueError(f"review response has no sections object; keys={sorted(data)}")
    if not expected:
        if len(result) < 2:
            raise ValueError("review response has too few sections")
        return result
    missing = [heading for heading in expected if not result.get(heading)]
    if missing:
        values = [body for body in result.values() if body]
        if len(values) < len(expected):
            raise ValueError(
                "review response has fewer sections than the context contract: "
                f"actual={len(values)}; expected={len(expected)}"
            )
        aligned = dict(zip(expected[:-1], values[: len(expected) - 1], strict=True))
        aligned[expected[-1]] = "\n\n".join(values[len(expected) - 1 :])
        return aligned
    return {heading: result[heading] for heading in expected}


def _sections_from_markdown(
    value: str, headings: tuple[str, ...] | list[str] | None = None
) -> dict[str, str] | None:
    expected = tuple(headings or ())
    matches = list(re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", value))
    result: dict[str, str] = {}
    for index, match in enumerate(matches):
        heading = _normalize_heading(match.group(1), expected)
        if expected and heading not in expected:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(value)
        body = value[match.end() : end].strip()
        if body:
            result[heading] = body
    if expected and all(result.get(heading) for heading in expected):
        return {heading: result[heading] for heading in expected}
    return result if len(result) >= 2 and not expected else None


def _article(title: str, sections: dict[str, str], headings: list[str] | tuple[str, ...]) -> str:
    blocks = [f"# {title.strip()}"]
    blocks.extend(f"## {heading}\n\n{sections[heading]}" for heading in headings)
    return "\n\n".join(blocks).rstrip() + "\n"


def _numeric_tokens(value: str) -> set[str]:
    return {token.replace(",", "") for token in _NUMBER.findall(_R_CITATION_GROUP.sub("", value))}


def _source_ids(value: str) -> list[int]:
    return [
        int(source_id)
        for group in _R_CITATION_GROUP.findall(value)
        for source_id in re.findall(r"R(\d{2})", group)
    ]


def _derived_numeric_tokens(sources: list[ReviewSource]) -> set[str]:
    derived: set[str] = set()
    for source in sources:
        text = source.title + " " + source.abstract
        for groups in re.findall(r"(?<!\d)([012])\s+([012])\s+([012])(?!\d)", text):
            derived.add("".join(groups))
        for year_text in re.findall(r"(?<!\d)(?:18|19|20)\d{2}(?!\d)", text):
            year = int(year_text)
            derived.add(str(year % 100))
            derived.add(str(year // 100 + 1))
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
    source_numbers.update(_derived_numeric_tokens(sources))
    source_numbers.add(str(len(sources)))
    outside = sorted(_numeric_tokens(article) - source_numbers)
    content_characters = len(re.sub(r"\s+", "", article))
    placeholders = [
        marker
        for marker in ("TODO", "TBD", "待补充", "待填写", "lorem ipsum")
        if marker.lower() in article.lower()
    ]
    leaks = [marker for marker in _PROCESS_LEAKS if marker.lower() in article.lower()]
    required_sources = min(15, max(1, (len(sources) * 2 + 2) // 3))
    required_occurrences = max(required_sources, min(24, required_sources * 2))
    failures: list[str] = []
    if content_characters < 3000:
        failures.append("fewer_than_3000_content_characters")
    if len(set(ids)) < required_sources:
        failures.append("insufficient_distinct_sources")
    if len(ids) < required_occurrences:
        failures.append("insufficient_citation_occurrences")
    if unknown:
        failures.append("unknown_source_ids")
    if outside:
        failures.append("numbers_outside_source_corpus")
    if placeholders:
        failures.append("placeholder_text_present")
    if leaks:
        failures.append("model_process_language_present")
    return {
        "status": "pass" if not failures else "fail",
        "failures": failures,
        "content_characters": content_characters,
        "citation_occurrences": len(ids),
        "distinct_sources": len(set(ids)),
        "required_distinct_sources": required_sources,
        "required_citation_occurrences": required_occurrences,
        "unknown_source_ids": unknown,
        "outside_corpus_numbers": outside,
        "placeholders": placeholders,
        "process_leaks": leaks,
    }


def _numbered_manuscript(
    article: str,
    sources: list[ReviewSource],
    evidence_boundary: str = (
        "本文事实依据限于所列来源的公开题录与公开摘要；综合判断是跨文献归纳，"
        "不是本流程新产生的实验或观测结果。"
    ),
) -> tuple[str, dict[str, int], dict[str, Any]]:
    order: list[int] = []
    for source_index in _source_ids(article):
        if source_index not in order:
            order.append(source_index)
    mapping = {f"R{source_index:02d}": index for index, source_index in enumerate(order, start=1)}

    def replace(match: re.Match[str]) -> str:
        indices = [int(value) for value in re.findall(r"R(\d{2})", match.group(1))]
        return "".join(f"[{mapping[f'R{source_index:02d}']}]" for source_index in indices)

    numbered = _R_CITATION_GROUP.sub(replace, article).rstrip()
    indexed = [(index, sources[source_index - 1]) for index, source_index in enumerate(order, 1)]
    manuscript = (
        f"{numbered}\n\n> 证据边界：{evidence_boundary}\n\n{render_reference_list(indexed)}"
    )
    references = {
        "url_to_unified_index": {
            sources[source_index - 1].canonical_url: index
            for index, source_index in enumerate(order, 1)
        }
    }
    return manuscript, mapping, references


def document_metrics(text: str) -> dict[str, Any]:
    body = re.split(r"(?mi)^#\s*(?:参考文献|references)\s*$", text)[0]
    cjk = len(_CJK.findall(body))
    characters = len(re.sub(r"\s+", "", body))
    headings = _HEADING.findall(body)
    paragraphs = [
        value.strip()
        for value in re.split(r"\n\s*\n", body)
        if value.strip() and not value.lstrip().startswith("#")
    ]
    sentences = [value.strip() for value in _SENTENCE.findall(body) if value.strip()]
    lengths = [len(value) for value in sentences]
    citations = [int(value) for value in re.findall(r"\[(\d+)\]", body)]
    return {
        "content_characters": characters,
        "chinese_characters": cjk,
        "headings": len(headings),
        "paragraphs": len(paragraphs),
        "sentences": len(sentences),
        "mean_sentence_characters": round(mean(lengths), 1) if lengths else 0,
        "max_sentence_characters": max(lengths, default=0),
        "citation_occurrences": len(citations),
        "unique_citations": len(set(citations)),
        "citations_per_1000_characters": round(len(citations) * 1000 / characters, 2)
        if characters
        else 0,
        "evidence_boundary_repetitions": sum(body.count(term) for term in ("证据边界", "公开摘要")),
        "generic_transition_count": sum(
            body.count(term) for term in ("综上所述", "值得注意的是", "总而言之")
        ),
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _delta(candidate: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    comparable = tuple(
        key
        for key, value in candidate.items()
        if isinstance(value, (int, float)) and key in baseline
    )
    return {key: round(candidate[key] - baseline[key], 2) for key in comparable}


def _blind_pair(candidate: str, baseline: str, seed: str) -> tuple[dict[str, str], dict[str, str]]:
    if int(seed[0], 16) % 2:
        return {"A": baseline, "B": candidate}, {"A": "baseline", "B": "candidate"}
    return {"A": candidate, "B": baseline}, {"A": "candidate", "B": "baseline"}


def _parse_editor_markdown(text: str, expected: tuple[str, ...]) -> list[dict[str, str]]:
    try:
        payload = LLMService._parse_json_object(text)
    except ValueError:
        payload = {}
    json_dimensions = payload.get("dimensions")
    if isinstance(json_dimensions, list) and len(json_dimensions) >= len(expected):
        parsed_json: list[dict[str, str]] = []
        for dimension, raw in zip(expected, json_dimensions, strict=False):
            if not isinstance(raw, dict):
                break
            winner = str(raw.get("winner") or raw.get("preference") or "").strip()
            if winner not in {"A", "B", "tie"}:
                break
            parsed_json.append(
                {
                    "dimension": dimension,
                    "winner": winner,
                    "gap": str(raw.get("gap") or ""),
                    "evidence": str(raw.get("evidence") or ""),
                    "recommendation": str(raw.get("recommendation") or ""),
                }
            )
        if len(parsed_json) == len(expected):
            return parsed_json
    pattern = re.compile(r"(?m)^#{2,4}\s*(?:\d+\s*[.、]\s*)?(.+?)\s*$")
    matches = list(pattern.finditer(text))
    blocks: dict[str, str] = {}
    ordered_blocks: list[str] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.end() : end]
        blocks[match.group(1).strip()] = block
        ordered_blocks.append(block)
    if len(ordered_blocks) < len(expected):
        starts = list(re.finditer(r"(?im)^(?:WINNER|较优文本)\s*[:：]", text))
        if len(starts) >= len(expected):
            ordered_blocks = [
                text[match.start() : starts[index + 1].start()]
                if index + 1 < len(starts)
                else text[match.start() :]
                for index, match in enumerate(starts[: len(expected)])
            ]
    result = []
    fields = {
        "winner": r"(?:WINNER|较优文本)\s*[:：]\s*`?(A|B|tie)`?",
        "gap": r"(?:GAP|差距)\s*[:：]\s*(.+)",
        "evidence": r"(?:EVIDENCE|依据)\s*[:：]\s*(.+)",
        "recommendation": r"(?:RECOMMENDATION|改造建议)\s*[:：]\s*(.+)",
    }
    for index, dimension in enumerate(expected):
        item = {"dimension": dimension}
        block = blocks.get(dimension, "")
        if not block and len(ordered_blocks) >= len(expected):
            block = ordered_blocks[index]
        for key, field_pattern in fields.items():
            match = re.search(field_pattern, block, re.I)
            item[key] = match.group(1).strip() if match else ""
        if item["winner"] not in {"A", "B", "tie"}:
            raise ValueError(f"blind editor Markdown has no winner for {dimension}")
        result.append(item)
    return result


def _request_digest(
    *,
    project_id: str,
    topic: str,
    objective: str,
    language: str,
    audience: str,
    writing_constraints: list[str],
    corpus_digest: str,
) -> str:
    value = {
        "project_id": project_id,
        "topic": topic,
        "objective": objective,
        "language": language,
        "audience": audience,
        "writing_constraints": writing_constraints,
        "corpus_sha256": corpus_digest,
    }
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _draft_length_instruction(writing_constraints: list[str]) -> str:
    if writing_constraints:
        return (
            "Follow any length requirement in writing_constraints. The deterministic grounding "
            "gate still requires at least 3000 content characters."
        )
    return "Target at least 5000 content characters."


def _compile_plan(memory: ResearchContextMemory) -> dict[str, Any]:
    concept_claims = [
        {"claim": concept.name, "source_ids": concept.source_ids} for concept in memory.concepts
    ]
    section_count = len(memory.section_headings)
    section_plans = []
    for index, heading in enumerate(memory.section_headings):
        assigned = concept_claims[index::section_count]
        if not assigned:
            assigned = [concept_claims[index % len(concept_claims)]]
        section_plans.append(
            {
                "heading": heading,
                "purpose": heading,
                "claims": assigned,
                "tension": memory.central_question,
            }
        )
    return {
        "central_thesis": memory.working_thesis,
        "central_question": memory.central_question,
        "comparison_axes": memory.comparison_axes,
        "section_plans": section_plans,
        "terminology": memory.terminology,
        "compiled_from": memory.memory_id,
    }


def _context_coverage(
    memory: ResearchContextMemory, manuscript: str
) -> tuple[dict[str, bool], list[str], float]:
    coverage = {
        concept.name: any(term in manuscript for term in [concept.name, *concept.aliases])
        for concept in memory.concepts
    }
    missing = [name for name, present in coverage.items() if not present]
    ratio = sum(coverage.values()) / len(coverage) if coverage else 0.0
    return coverage, missing, ratio


class AgentReviewService:
    def __init__(self, llm: LLMService):
        self.llm = llm
        self.skill = ScientificReviewSkillLoader.load()

    def _complete(self, *, system: str, user: str, stage: str, max_tokens: int) -> LLMJsonResult:
        print(f"[agent-review] {stage}: started", flush=True)
        result = self.llm.complete_json_result(system=system, user=user, max_tokens=max_tokens)
        if result is None:
            raise RuntimeError(f"managed LLM is unavailable at {stage}")
        print(f"[agent-review] {stage}: completed", flush=True)
        return result

    def _context_memory(
        self,
        *,
        project_id: str,
        topic: str,
        objective: str,
        language: str,
        audience: str,
        writing_constraints: list[str],
        sources: list[ReviewSource],
        catalog: str,
        corpus_digest: str,
        request_digest: str,
        system: str,
    ) -> tuple[ResearchContextMemory, dict[str, Any]]:
        call = self._complete(
            system=system,
            stage="context_memory",
            max_tokens=8000,
            user=(
                "Build temporary research working memory from this request and evidence catalog. "
                "This memory describes the situation; it must not select tools, grant permissions, "
                "or invoke a domain package. Return JSON with central_question, working_thesis, "
                "concepts (name, aliases, source_ids), comparison_axes, section_headings, "
                "terminology, and evidence_boundary. Use 5-14 body headings including an abstract "
                "and conclusion but excluding references. Every concept must cite valid Rxx IDs. "
                f"Topic: {topic}\nObjective: {objective}\n"
                f"Language: {language}\nAudience: {audience}\n"
                f"Constraints: {writing_constraints}\n\nEvidence catalog:\n{catalog}"
            ),
        )
        data = call.data
        memory = ResearchContextMemory(
            project_id=project_id,
            topic=topic,
            objective=objective,
            language=language,
            audience=audience,
            central_question=data.get("central_question", ""),
            working_thesis=data.get("working_thesis", ""),
            concepts=[ContextConcept.model_validate(item) for item in data.get("concepts", [])],
            comparison_axes=data.get("comparison_axes", []),
            section_headings=data.get("section_headings", []),
            terminology=data.get("terminology", {}),
            evidence_boundary=data.get("evidence_boundary", ""),
            writing_constraints=writing_constraints,
            corpus_sha256=corpus_digest,
            request_sha256=request_digest,
        )
        known = {f"R{index:02d}" for index in range(1, len(sources) + 1)}
        unknown = sorted(
            {source_id for concept in memory.concepts for source_id in concept.source_ids} - known
        )
        if unknown:
            raise ValueError(f"context memory cites unknown source IDs: {unknown}")
        return memory, _receipt(call, stage="context_memory")

    def contextualize(
        self,
        corpus_path: Path,
        *,
        project_id: str,
        topic: str,
        objective: str,
        language: str,
        audience: str,
        writing_constraints: list[str],
        checkpoint_dir: Path | None = None,
    ) -> dict[str, Any]:
        sources = load_review_corpus(corpus_path)
        catalog = _source_catalog(sources)
        digest = corpus_sha256(corpus_path)
        request_digest = _request_digest(
            project_id=project_id,
            topic=topic,
            objective=objective,
            language=language,
            audience=audience,
            writing_constraints=writing_constraints,
            corpus_digest=digest,
        )
        system = (
            "You are the AutoResearch Writer Agent scientific-review service. Apply the bundled "
            "genre workflow. The supplied evidence catalog is the only factual source.\n\n"
            + self.skill.text
        )
        checkpoint = checkpoint_dir / "RESEARCH_CONTEXT_MEMORY.json" if checkpoint_dir else None
        receipts: list[dict[str, Any]] = []
        if checkpoint and checkpoint.is_file():
            memory = ResearchContextMemory.model_validate_json(
                checkpoint.read_text(encoding="utf-8")
            )
            if memory.request_sha256 != request_digest or memory.corpus_sha256 != digest:
                raise ValueError("context checkpoint identity does not match the current request")
            receipts.append({"stage": "context_memory", "checkpoint_reused": True})
        else:
            memory, receipt = self._context_memory(
                project_id=project_id,
                topic=topic,
                objective=objective,
                language=language,
                audience=audience,
                writing_constraints=writing_constraints,
                sources=sources,
                catalog=catalog,
                corpus_digest=digest,
                request_digest=request_digest,
                system=system,
            )
            receipts.append(receipt)
            if checkpoint:
                checkpoint.parent.mkdir(parents=True, exist_ok=True)
                checkpoint.write_text(memory.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return {
            "context_memory": memory.model_dump(mode="json"),
            "request_digest": request_digest,
            "sources": sources,
            "receipts": receipts,
            "checkpoint_origin": {
                "provider": getattr(getattr(self.llm, "settings", None), "llm_provider", None),
                "model": getattr(getattr(self.llm, "settings", None), "llm_model", None),
                "reused": any(item.get("checkpoint_reused") for item in receipts),
            },
        }

    def generate(
        self,
        corpus_path: Path,
        *,
        project_id: str,
        topic: str,
        objective: str,
        language: str,
        audience: str,
        writing_constraints: list[str],
        checkpoint_dir: Path | None = None,
    ) -> dict[str, Any]:
        sources = load_review_corpus(corpus_path)
        catalog = _source_catalog(sources)
        digest = corpus_sha256(corpus_path)
        request_digest = _request_digest(
            project_id=project_id,
            topic=topic,
            objective=objective,
            language=language,
            audience=audience,
            writing_constraints=writing_constraints,
            corpus_digest=digest,
        )
        system = (
            "You are the AutoResearch Writer Agent scientific-review service. Apply the bundled "
            "genre workflow. The supplied evidence catalog is the only factual source.\n\n"
            + self.skill.text
        )
        receipts: list[dict[str, Any]] = []
        context_checkpoint = (
            checkpoint_dir / "RESEARCH_CONTEXT_MEMORY.json" if checkpoint_dir else None
        )
        if context_checkpoint and context_checkpoint.is_file():
            memory = ResearchContextMemory.model_validate_json(
                context_checkpoint.read_text(encoding="utf-8")
            )
            if memory.request_sha256 != request_digest or memory.corpus_sha256 != digest:
                raise ValueError("context checkpoint identity does not match the current request")
            receipts.append({"stage": "context_memory", "checkpoint_reused": True})
        else:
            memory, memory_receipt = self._context_memory(
                project_id=project_id,
                topic=topic,
                objective=objective,
                language=language,
                audience=audience,
                writing_constraints=writing_constraints,
                sources=sources,
                catalog=catalog,
                corpus_digest=digest,
                request_digest=request_digest,
                system=system,
            )
            receipts.append(memory_receipt)
            if context_checkpoint:
                context_checkpoint.parent.mkdir(parents=True, exist_ok=True)
                context_checkpoint.write_text(
                    memory.model_dump_json(indent=2) + "\n", encoding="utf-8"
                )
        headings = memory.section_headings
        plan_checkpoint = checkpoint_dir / "AGENT_REVIEW_PLAN.json" if checkpoint_dir else None
        if plan_checkpoint and plan_checkpoint.is_file():
            plan = json.loads(plan_checkpoint.read_text(encoding="utf-8"))
            receipts.append({"stage": "plan", "checkpoint_reused": True})
        else:
            plan = _compile_plan(memory)
            receipts.append(
                {
                    "stage": "plan",
                    "compiled_from_context_memory": True,
                    "provider": None,
                    "model": None,
                    "calls": [],
                }
            )
        if plan.get("compiled_from") == memory.memory_id:
            plan = _compile_plan(memory)
        normalized_plans: list[dict[str, Any]] = []
        for item in plan.get("section_plans", []):
            if not isinstance(item, dict):
                continue
            normalized_plans.append(
                {
                    **item,
                    "heading": _normalize_heading(item.get("heading"), headings),
                }
            )
        plan["section_plans"] = normalized_plans
        planned = [item["heading"] for item in normalized_plans]
        if any(heading not in planned for heading in headings):
            if len(normalized_plans) != len(headings):
                raise ValueError(
                    "review plan section count does not match context headings: "
                    f"planned={len(normalized_plans)}; expected={len(headings)}"
                )
            normalized_plans = [
                {**item, "heading": heading}
                for item, heading in zip(normalized_plans, headings, strict=True)
            ]
            plan["section_plans"] = normalized_plans
        if plan_checkpoint:
            plan_checkpoint.write_text(
                json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        draft_checkpoint = checkpoint_dir / "AGENT_REVIEW_DRAFT.md" if checkpoint_dir else None
        if draft_checkpoint and draft_checkpoint.is_file():
            draft = draft_checkpoint.read_text(encoding="utf-8")
            if _sections_from_markdown(draft, headings) is None:
                raise ValueError("draft checkpoint does not match context headings")
            receipts.append({"stage": "draft", "checkpoint_reused": True})
        else:
            draft_call = self._complete(
                system=system,
                stage="draft",
                max_tokens=32000,
                user=(
                    "Write a complete scholarly review in the requested language. Return one JSON "
                    "object with title and sections. Sections must use exactly the working-memory "
                    "headings. Use [R01] citations for factual claims; do not write a references "
                    "list; do not invent facts or numbers outside the catalog. Develop comparisons "
                    "and causal reasoning, not a source-by-source list. "
                    f"{_draft_length_instruction(writing_constraints)}\n\n"
                    f"Working memory:\n{memory.model_dump_json()}\n\n"
                    f"Plan:\n{json.dumps(plan, ensure_ascii=False)}\n\n"
                    f"Evidence catalog:\n{catalog}"
                ),
            )
            draft_sections = _sections(draft_call.data, headings)
            draft = _article(str(draft_call.data.get("title") or topic), draft_sections, headings)
            receipts.append(_receipt(draft_call, stage="draft"))
            if draft_checkpoint:
                draft_checkpoint.write_text(draft, encoding="utf-8")
        revision_checkpoint = (
            checkpoint_dir / "AGENT_REVIEW_REVISION_CANDIDATE.md" if checkpoint_dir else None
        )
        if revision_checkpoint and revision_checkpoint.is_file():
            revised = revision_checkpoint.read_text(encoding="utf-8")
            if _sections_from_markdown(revised, headings) is None:
                raise ValueError("revision checkpoint does not match context headings")
            receipts.append({"stage": "whole_document_revision", "checkpoint_reused": True})
        else:
            revise_call = self._complete(
                system=system,
                stage="whole_document_revision",
                max_tokens=32000,
                user=(
                    "Revise the complete draft as a document. Preserve supported claims and [Rxx] "
                    "citations; improve argument progression, cross-source synthesis, terminology "
                    "consistency, and paragraph variation. Remove process language and repeated "
                    "disclaimers. Do not add facts or numbers. Return JSON with title and exactly "
                    "the same sections.\n\n"
                    f"Working memory:\n{memory.model_dump_json()}\n\n"
                    f"Evidence catalog:\n{catalog}\n\nDraft:\n{draft}"
                ),
            )
            revised_sections = _sections(revise_call.data, headings)
            revised = _article(
                str(revise_call.data.get("title") or topic), revised_sections, headings
            )
            receipts.append(_receipt(revise_call, stage="whole_document_revision"))
            if revision_checkpoint:
                revision_checkpoint.write_text(revised, encoding="utf-8")
        grounding = _validate_grounding(revised, sources)
        if grounding["status"] != "pass":
            raise ValueError(f"generated review failed grounding gate: {grounding}")
        manuscript, mapping, references = _numbered_manuscript(
            revised, sources, memory.evidence_boundary
        )
        concept_coverage, missing, coverage_ratio = _context_coverage(memory, revised)
        coverage_pass = coverage_ratio >= 0.8
        quality = {
            "status": "pass",
            "failures": [],
            "context_coverage_status": (
                "pass" if coverage_pass else "diagnostic_low_exact_term_coverage"
            ),
            "missing_concepts": missing,
            "concept_coverage_ratio": round(coverage_ratio, 4),
            "concept_coverage": concept_coverage,
            "metrics": document_metrics(manuscript),
        }
        if checkpoint_dir:
            checkpoint_dir.mkdir(parents=True, exist_ok=True)
            (checkpoint_dir / "RESEARCH_CONTEXT_MEMORY.json").write_text(
                memory.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
        return {
            "context_memory": memory.model_dump(mode="json"),
            "request_digest": request_digest,
            "plan": plan,
            "draft": draft,
            "manuscript": manuscript,
            "mapping": mapping,
            "grounding": grounding,
            "quality": quality,
            "grounding_repair": None,
            "coverage_repair": None,
            "sources": sources,
            "receipts": receipts,
            "checkpoint_origin": {
                "provider": getattr(getattr(self.llm, "settings", None), "llm_provider", None),
                "model": getattr(getattr(self.llm, "settings", None), "llm_model", None),
                "reused": any(item.get("checkpoint_reused") for item in receipts),
            },
        }

    def compare(
        self,
        *,
        candidate_path: Path,
        baseline_path: Path,
        checkpoint_dir: Path | None = None,
        topic: str = "the supplied research topic",
    ) -> dict[str, Any]:
        candidate = candidate_path.read_text(encoding="utf-8")
        baseline = baseline_path.read_text(encoding="utf-8")
        seed = hashlib.sha256((candidate + baseline).encode("utf-8")).hexdigest()
        pair, mapping = _blind_pair(candidate, baseline, seed)
        groups = (
            ("研究聚焦与结构", "跨文献综合", "机制解释"),
            ("证据与引用校准", "学术表达", "局限与研究空白"),
        )
        dimensions: list[dict[str, str]] = []
        editor_receipts: list[dict[str, Any]] = []
        for index, expected in enumerate(groups, start=1):
            result = self.llm.complete(
                system=(
                    "You are a scholarly editor. Compare two anonymous reviews without "
                    "guessing authorship."
                ),
                user=(
                    f"Topic: {topic}. Evaluate only {list(expected)}. Return exactly three "
                    "Markdown blocks. Each block starts with `### dimension` and contains "
                    "WINNER: A|B|tie, GAP, EVIDENCE, and RECOMMENDATION fields. Do not add "
                    "an introduction or conclusion.\n\n"
                    f"Text A:\n{pair['A']}\n\nText B:\n{pair['B']}"
                ),
                max_tokens=5000,
                thinking=False,
            )
            if result is None:
                raise RuntimeError("managed LLM is unavailable at blind comparison")
            dimensions.extend(_parse_editor_markdown(result.text, expected))
            editor_receipts.append(
                {
                    "stage": f"blind_editor_group_{index}",
                    "provider": result.provider,
                    "model": result.model,
                    "calls": [result.raw],
                }
            )
        for item in dimensions:
            item["winner"] = mapping.get(item["winner"], item["winner"])
        counts = {
            "candidate": sum(item["winner"] == "candidate" for item in dimensions),
            "baseline": sum(item["winner"] == "baseline" for item in dimensions),
            "tie": sum(item["winner"] == "tie" for item in dimensions),
        }
        preference = "tie"
        if counts["candidate"] > counts["baseline"]:
            preference = "candidate"
        elif counts["baseline"] > counts["candidate"]:
            preference = "baseline"
        candidate_metrics = document_metrics(candidate)
        baseline_metrics = document_metrics(baseline)
        return {
            "schema_version": 2,
            "generated_at": datetime.now(UTC).isoformat(),
            "candidate": {"path": str(candidate_path), "sha256": _sha256(candidate_path)},
            "baseline": {"path": str(baseline_path), "sha256": _sha256(baseline_path)},
            "deterministic_metrics": {
                "candidate": candidate_metrics,
                "baseline": baseline_metrics,
                "candidate_minus_baseline": _delta(candidate_metrics, baseline_metrics),
            },
            "blind_mapping": mapping,
            "model_editor_assessment": {
                "preference": preference,
                "winner_counts": counts,
                "overall_reason": "Overall preference follows the six blind dimension votes.",
                "dimensions": dimensions,
            },
            "editor_receipt": editor_receipts,
        }


def render_comparison(report: dict[str, Any]) -> str:
    editor = report["model_editor_assessment"]
    lines = [
        "# 候选综述与指定基准的质量差距",
        "",
        f"- 候选稿：`{report['candidate']['path']}`",
        f"- 指定基准：`{report['baseline']['path']}`",
        f"- 盲化编辑评估偏好：`{editor.get('preference', 'unknown')}`",
        "",
        "## 盲化编辑评估",
        "",
        str(editor.get("overall_reason", "")),
    ]
    for item in editor.get("dimensions", []):
        lines.extend(
            [
                "",
                f"### {item['dimension']}",
                "",
                f"- 较优文本：`{item['winner']}`",
                f"- 差距：{item['gap']}",
                f"- 依据：{item['evidence']}",
                f"- 改造建议：{item['recommendation']}",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def generation_receipt(
    *,
    corpus_path: Path,
    manuscript_path: Path,
    result: dict[str, Any],
    started: datetime,
) -> dict[str, Any]:
    receipts = result["receipts"]
    live = [item for item in receipts if item.get("provider") and item.get("model")]
    last = live[-1] if live else {}
    checkpoint_origin = result.get("checkpoint_origin", {})
    return {
        "schema_version": 2,
        "status": "completed",
        "started_at": started.isoformat(),
        "completed_at": datetime.now(UTC).isoformat(),
        "corpus": {"path": str(corpus_path), "sha256": corpus_sha256(corpus_path)},
        "context_memory": {
            "memory_id": result["context_memory"]["memory_id"],
            "request_sha256": result["request_digest"],
            "sha256": hashlib.sha256(
                json.dumps(result["context_memory"], ensure_ascii=False, sort_keys=True).encode(
                    "utf-8"
                )
            ).hexdigest(),
        },
        "manuscript": {"path": str(manuscript_path), "sha256": _sha256(manuscript_path)},
        "skill": ScientificReviewSkillLoader.safe_status(),
        "llm": {
            "provider": last.get("provider") or checkpoint_origin.get("provider"),
            "model": last.get("model") or checkpoint_origin.get("model"),
            "managed_profile": True,
            "checkpoint_reused": bool(checkpoint_origin.get("reused")),
            "calls": receipts,
        },
        "grounding": result["grounding"],
        "quality": result["quality"],
    }
