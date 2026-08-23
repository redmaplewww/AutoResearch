from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import MethodType
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "paper-projects/md-metal-ductile-fracture-review"
DEFAULT_CORPUS = PROJECT / "02_literature/REVIEW_CORPUS.json"
EXTERNAL_STORM = ROOT / ".external/storm"
UPSTREAM_MANIFEST = ROOT / "integrations/storm/UPSTREAM.json"
DEFAULT_STORM_OUTPUT = EXTERNAL_STORM / "results/glm-md-ductile-fracture-review"

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EXTERNAL_STORM))

from knowledge_storm import (  # noqa: E402
    STORMWikiLMConfigs,
    STORMWikiRunner,
    STORMWikiRunnerArguments,
)
from knowledge_storm.lm import LitellmModel  # noqa: E402
from knowledge_storm.storm_wiki.modules import persona_generator  # noqa: E402
from knowledge_storm.utils import FileIOHelper  # noqa: E402

from autoresearch.storm_review import (  # noqa: E402
    CorpusRM,
    ReviewSource,
    compose_manuscript,
    corpus_sha256,
    load_review_corpus,
    render_quality_report,
    review_quality_report,
    source_lookup,
)

TOPIC = "Molecular dynamics of ductile fracture in metals"


class ChineseReviewModel(LitellmModel):
    def __init__(self, *, role_instruction: str, **kwargs: Any):
        super().__init__(**kwargs)
        self.role_instruction = role_instruction

    def __call__(self, prompt=None, messages=None, **kwargs):
        if messages:
            messages = [
                {"role": "system", "content": self.role_instruction},
                *messages,
            ]
            return super().__call__(messages=messages, **kwargs)
        return super().__call__(
            messages=[
                {"role": "system", "content": self.role_instruction},
                {"role": "user", "content": prompt or ""},
            ],
            **kwargs,
        )


def _install_storm_runtime_guards() -> None:
    def write_utf8(value: str, path: str) -> None:
        Path(path).write_text(value, encoding="utf-8")

    def load_utf8(path: str) -> str:
        return "\n".join(Path(path).read_text(encoding="utf-8").splitlines(True))

    def governed_outline_stub(url: str) -> tuple[str, str]:
        del url
        return "External Wikipedia outline disabled", "N/A"

    FileIOHelper.write_str = staticmethod(write_utf8)
    FileIOHelper.load_str = staticmethod(load_utf8)
    persona_generator.get_wiki_page_title_and_toc = governed_outline_stub


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_upstream() -> dict[str, Any]:
    return json.loads(UPSTREAM_MANIFEST.read_text(encoding="utf-8"))


def _verify_storm(upstream: dict[str, Any]) -> str:
    if not (EXTERNAL_STORM / ".git").exists():
        raise FileNotFoundError(
            "isolated STORM clone is missing; see docs/STORM_GLM_REVIEW.md"
        )
    result = subprocess.run(
        ["git", "-C", str(EXTERNAL_STORM), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    commit = result.stdout.strip()
    if commit != upstream["fixed_commit"]:
        raise RuntimeError(
            f"STORM commit mismatch: expected {upstream['fixed_commit']}, got {commit}"
        )
    license_text = (EXTERNAL_STORM / "LICENSE").read_text(encoding="utf-8")
    if "MIT License" not in license_text:
        raise RuntimeError("STORM license no longer matches the audited MIT license")
    return commit


def _managed_config() -> tuple[str, str, str]:
    load_dotenv(ROOT / ".env.local", override=True)
    api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL")
    model = os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL")
    provider = os.getenv("LLM_PROVIDER", "")
    if not api_key or not base_url or not model:
        raise RuntimeError("managed LLM profile is incomplete")
    if provider and provider.lower() not in {"glm", "openai-compatible"}:
        raise RuntimeError(f"expected managed glm profile, got {provider!r}")
    if model.lower() != "glm-5.2":
        raise RuntimeError(f"expected glm-5.2, got {model!r}")
    return api_key, base_url.rstrip("/"), model


def _model(
    *,
    api_key: str,
    base_url: str,
    model: str,
    max_tokens: int,
    instruction: str,
    thinking: bool = False,
) -> ChineseReviewModel:
    return ChineseReviewModel(
        role_instruction=instruction,
        model=f"openai/{model}",
        api_key=api_key,
        api_base=base_url,
        max_tokens=max_tokens,
        temperature=0.15,
        cache=False,
        timeout=360,
        extra_body={
            "thinking": {"type": "enabled" if thinking else "disabled"},
            **({"reasoning_effort": "high"} if thinking else {}),
        },
    )


def _patch_information_table(
    information_table: Any, sources: list[ReviewSource]
) -> None:
    all_sources = source_lookup(sources)
    available_sources = [
        all_sources[url.rstrip("/")]
        for url in information_table.url_to_info
        if url.rstrip("/") in all_sources
    ]
    if not available_sources:
        raise RuntimeError("STORM research did not retain any governed corpus source")

    def prepare(table) -> None:
        table.governed_retriever = CorpusRM(available_sources, k=8)

    def retrieve(table, queries, search_top_k):
        results = table.governed_retriever.forward(queries)
        selected = []
        for result in results[:search_top_k]:
            selected.append(copy.deepcopy(table.url_to_info[result["url"]]))
        return selected

    information_table.prepare_table_for_retrieval = MethodType(prepare, information_table)
    information_table.retrieve_information = MethodType(retrieve, information_table)


class GovernedSTORMRunner(STORMWikiRunner):
    def __init__(self, *args: Any, governed_sources: list[ReviewSource], **kwargs: Any):
        self.governed_sources = governed_sources
        super().__init__(*args, **kwargs)

    def run_article_generation_module(
        self, outline, information_table, callback_handler=None
    ):
        _patch_information_table(information_table, self.governed_sources)
        return super().run_article_generation_module(
            outline=outline,
            information_table=information_table,
            callback_handler=callback_handler,
        )


def _source_catalog(sources: list[ReviewSource]) -> str:
    blocks: list[str] = []
    for index, source in enumerate(sources, start=1):
        blocks.append(
            "\n".join(
                [
                    f"[{index}] {source.title}",
                    f"Year: {source.year}; Journal: {source.journal}; DOI: {source.doi}",
                    f"Themes: {', '.join(source.themes)}",
                    f"Public abstract: {source.abstract}",
                ]
            )
        )
    return "\n\n".join(blocks)


def _full_reference_map(sources: list[ReviewSource]) -> dict[str, Any]:
    return {
        "url_to_unified_index": {
            source.canonical_url: index for index, source in enumerate(sources, start=1)
        },
        "url_to_info": {},
    }


def _final_prompt(
    *, storm_draft: str, storm_outline: str, sources: list[ReviewSource]
) -> str:
    return f"""You are the final writing stage of a source-governed STORM review workflow.

Write a complete Chinese scholarly review titled
《分子动力学中金属韧性断裂：原子机制、控制变量与多尺度挑战》.
The article must be self-contained and approximately 7,000–11,000 Chinese
characters, excluding references.

Required top-level sections:
1. 摘要
2. 研究范围与证据方法
3. 从连续体韧性损伤到原子尺度问题
4. 分子动力学建模与可比性
5. 孔洞形核、长大与聚集
6. 位错、孪晶与剪切局域化的竞争
7. 应力状态、应变率、温度与微结构效应
8. 动态断裂、冲击与层裂中的机制变化
9. 多尺度衔接与本构建模
10. 局限、文献共识、综合判断与研究空白
11. 未来研究方向
12. 结语

Evidence rules:
- The numbered source catalog below is the only factual evidence. Cite claims with [n].
- Use at least 15 distinct sources and at least 24 citation occurrences,
  distributed across the article.
- Never invent a material, potential, loading condition, numerical value,
  conclusion, or experiment absent from the supplied abstracts.
- Explicitly separate “文献共识”, “综合判断”, and “研究空白”. A synthesis
  must not be phrased as a new simulation result.
- State that public abstracts permit mechanism-level synthesis but not full
  method-quality appraisal.
- Explain potential selection, cell size, boundary/loading conditions,
  timescale, strain-rate gap, defect initialization, mechanism identifiers,
  uncertainty, and reproducibility as comparison requirements. If the catalog
  does not support a factual assertion, present it as a methodological
  requirement rather than a literature finding.
- Discuss void nucleation, growth, coalescence; dislocation emission/absorption,
  twinning, shear localization; stress triaxiality, strain rate, temperature,
  grain boundaries and grain size; dynamic fracture/spall; continuum and
  multiscale links.
- Do not include a reference list; it will be appended deterministically.
- Do not mention prompts, token counts, API configuration, or claim that full texts were reviewed.
- Output Markdown only, beginning with one H1 title.

STORM-generated outline:
---
{storm_outline}
---

STORM-generated grounded draft to reorganize and deepen:
---
{storm_draft}
---

Governed public-abstract source catalog:
---
{_source_catalog(sources)}
---
"""


def _strip_fence(value: str) -> str:
    value = value.strip()
    if value.startswith("```") and value.endswith("```"):
        lines = value.splitlines()
        value = "\n".join(lines[1:-1]).strip()
    return value


def _usage(models: dict[str, LitellmModel]) -> dict[str, Any]:
    by_role: dict[str, Any] = {}
    prompt_total = 0
    completion_total = 0
    for role, model in models.items():
        value = model.get_usage_and_reset()
        usage = next(iter(value.values()))
        prompt_total += int(usage.get("prompt_tokens", 0))
        completion_total += int(usage.get("completion_tokens", 0))
        by_role[role] = {
            "prompt_tokens": int(usage.get("prompt_tokens", 0)),
            "completion_tokens": int(usage.get("completion_tokens", 0)),
        }
        model.history.clear()
    return {
        "by_role": by_role,
        "prompt_tokens": prompt_total,
        "completion_tokens": completion_total,
    }


def _source_map(sources: list[ReviewSource]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "evidence_scope": "public_abstract",
        "sources": [
            {
                "citation_index": index,
                "source_id": source.source_id,
                "title": source.title,
                "year": source.year,
                "doi": source.doi,
                "canonical_url": source.canonical_url,
                "evidence_url": source.evidence_url,
                "evidence_scope": source.evidence_scope,
                "abstract_sha256": hashlib.sha256(
                    source.abstract.encode("utf-8")
                ).hexdigest(),
                "crossref_update_status": source.crossref_update_status,
            }
            for index, source in enumerate(sources, start=1)
        ],
    }


def run(corpus_path: Path, storm_output: Path) -> dict[str, Any]:
    started = datetime.now(UTC)
    _install_storm_runtime_guards()
    upstream = _load_upstream()
    commit = _verify_storm(upstream)
    api_key, base_url, model_name = _managed_config()
    sources = load_review_corpus(corpus_path)

    common = {"api_key": api_key, "base_url": base_url, "model": model_name}
    models: dict[str, ChineseReviewModel] = {
        "conversation": _model(
            **common,
            max_tokens=2400,
            instruction=(
                "你是 STORM 的资料访谈回答者。只依据检索返回的公开摘要回答；正文用中文，"
                "检索查询使用英文术语；不得用模型记忆补造材料事实。"
            ),
        ),
        "question": _model(
            **common,
            max_tokens=2400,
            instruction=(
                "你是 STORM 的观点与问题设计器。构造互补的科研视角和具体问题；涉及检索时"
                "使用英文材料与断裂术语，避免宽泛提问。"
            ),
        ),
        "outline": _model(
            **common,
            max_tokens=5000,
            instruction=(
                "你是中文材料科学综述的提纲编辑。依据收集信息组织机制、变量、方法、"
                "多尺度衔接、局限和研究空白，不生成无证据结论。"
            ),
        ),
        "article": _model(
            **common,
            max_tokens=7000,
            instruction=(
                "你是中文材料科学综述作者。只根据传入来源片段写作，保留 [n] 引用，"
                "区分文献发现、综合推断与研究空白。"
            ),
        ),
        "polish": _model(
            **common,
            max_tokens=32000,
            thinking=True,
            instruction=(
                "你是严谨的中文综述总编辑。严格遵守用户给定来源目录和引用编号，"
                "不添加来源之外的事实，不把摘要级证据表述为全文审读。"
            ),
        ),
    }

    lm_configs = STORMWikiLMConfigs()
    lm_configs.set_conv_simulator_lm(models["conversation"])
    lm_configs.set_question_asker_lm(models["question"])
    lm_configs.set_outline_gen_lm(models["outline"])
    lm_configs.set_article_gen_lm(models["article"])
    lm_configs.set_article_polish_lm(models["polish"])
    rm = CorpusRM(sources, k=6)
    args = STORMWikiRunnerArguments(
        output_dir=str(storm_output),
        max_conv_turn=2,
        max_perspective=3,
        max_search_queries_per_turn=2,
        search_top_k=6,
        retrieve_top_k=6,
        max_thread_num=1,
    )
    runner = GovernedSTORMRunner(
        args, lm_configs, rm, governed_sources=sources
    )
    runner.run(
        topic=TOPIC,
        do_research=True,
        do_generate_outline=True,
        do_generate_article=True,
        do_polish_article=False,
    )
    article_dir = Path(runner.article_output_dir)
    storm_outline = (article_dir / "storm_gen_outline.txt").read_text(encoding="utf-8")
    storm_draft = (article_dir / "storm_gen_article.txt").read_text(encoding="utf-8")
    storm_references = json.loads(
        (article_dir / "url_to_info.json").read_text(encoding="utf-8")
    )
    conversation_log = json.loads(
        (article_dir / "conversation_log.json").read_text(encoding="utf-8")
    )
    research_query_count = sum(
        len(turn.get("search_queries") or [])
        for conversation in conversation_log
        for turn in conversation.get("dlg_turns", [])
    )

    final_output = models["polish"](
        prompt=_final_prompt(
            storm_draft=storm_draft,
            storm_outline=storm_outline,
            sources=sources,
        )
    )[0]
    final_article = _strip_fence(final_output)
    references = _full_reference_map(sources)
    manuscript, _ = compose_manuscript(final_article, references, sources)
    quality = review_quality_report(manuscript, references, sources)

    writing_dir = PROJECT / "05_writing"
    review_dir = PROJECT / "06_review"
    writing_dir.mkdir(parents=True, exist_ok=True)
    review_dir.mkdir(parents=True, exist_ok=True)
    manuscript_path = writing_dir / "MANUSCRIPT_REVIEW.md"
    outline_path = writing_dir / "STORM_OUTLINE.md"
    draft_path = writing_dir / "STORM_DRAFT.md"
    source_map_path = writing_dir / "CITATION_SOURCE_MAP.json"
    quality_json_path = review_dir / "QUALITY_REPORT.json"
    quality_md_path = review_dir / "QUALITY_REPORT.md"
    manuscript_path.write_text(manuscript, encoding="utf-8")
    outline_path.write_text(storm_outline.rstrip() + "\n", encoding="utf-8")
    draft_path.write_text(storm_draft.rstrip() + "\n", encoding="utf-8")
    source_map_path.write_text(
        json.dumps(_source_map(sources), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    quality_json_path.write_text(
        json.dumps(quality, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    quality_md_path.write_text(render_quality_report(quality), encoding="utf-8")

    usage = _usage(models)
    ended = datetime.now(UTC)
    receipt = {
        "schema_version": 1,
        "status": "completed" if quality["status"] == "pass" else "quality_gate_failed",
        "started_at": started.isoformat(),
        "completed_at": ended.isoformat(),
        "duration_seconds": round((ended - started).total_seconds(), 3),
        "upstream": {
            "repository": upstream["repository"],
            "commit": commit,
            "license": upstream["license"],
            "github_snapshot": upstream["github_snapshot"],
        },
        "llm": {
            "provider": "glm",
            "model": model_name,
            "managed_profile": True,
            "base_url_configured": True,
            "credential_configured": True,
            "raw_prompt_persisted": False,
            "raw_response_persisted": False,
            "usage": usage,
        },
        "retrieval": {
            "type": "governed_local_public_abstract_corpus",
            "wikipedia_outline_fetch": "disabled",
            "source_count": len(sources),
            "storm_draft_cited_source_count": len(
                storm_references.get("url_to_unified_index", {})
            ),
            "query_count": research_query_count,
            "corpus_sha256": corpus_sha256(corpus_path),
        },
        "storm_parameters": {
            "max_conv_turn": args.max_conv_turn,
            "max_perspective": args.max_perspective,
            "max_search_queries_per_turn": args.max_search_queries_per_turn,
            "search_top_k": args.search_top_k,
            "retrieve_top_k": args.retrieve_top_k,
            "max_thread_num": args.max_thread_num,
            "polish_stage": "source-bound Chinese synthesis after STORM draft",
            "thinking": {
                "storm_research_outline_article": "disabled",
                "final_source_bound_synthesis": "enabled_high",
            },
        },
        "quality_status": quality["status"],
        "artifacts": {
            str(path.relative_to(ROOT)).replace("\\", "/"): _sha256(path)
            for path in (
                corpus_path,
                outline_path,
                draft_path,
                manuscript_path,
                source_map_path,
                quality_json_path,
                quality_md_path,
            )
        },
        "untracked_runtime": {
            "storm_output_directory": str(article_dir.relative_to(ROOT)).replace(
                "\\", "/"
            ),
            "contains_intermediate_model_text": True,
            "git_ignored": True,
        },
    }
    receipt_path = writing_dir / "STORM_GLM_RECEIPT.json"
    receipt_path.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {
        "status": receipt["status"],
        "manuscript": str(manuscript_path),
        "receipt": str(receipt_path),
        "quality": quality,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--storm-output", type=Path, default=DEFAULT_STORM_OUTPUT)
    args = parser.parse_args()
    result = run(args.corpus.resolve(), args.storm_output.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] != "completed":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
