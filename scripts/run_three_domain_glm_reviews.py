from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from autoresearch.api import create_api
from autoresearch.application import AutoResearchApplication
from autoresearch.config import Settings

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = ROOT / "evidence" / "AR014_THREE_DOMAIN_REVIEWS"
OPENALEX = "https://api.openalex.org/works/https://doi.org/"
RUN_KEY = "ar014-three-domain-short-review-20260827-v7"

CASES: tuple[dict[str, Any], ...] = (
    {
        "project_id": "ar014-materials-ductile-fracture",
        "field": "材料科学",
        "topic": "分子动力学中的金属韧性断裂机制",
        "objective": "简要综合孔洞演化、位错活动、应力状态和微观结构之间的机制联系",
        "audience": "计算材料与断裂力学科研读者",
        "source": "existing_public_abstract_corpus",
    },
    {
        "project_id": "ar014-software-reproducible-builds",
        "field": "软件工程",
        "topic": "软件供应链中的可复现构建证据",
        "objective": "简要比较可复现构建、构建隔离、来源证明和供应链保证之间的关系",
        "audience": "软件工程与供应链安全科研读者",
        "dois": (
            "10.1109/ms.2021.3073045",
            "10.1109/sp46215.2023.10179320",
            "10.1007/s11219-022-09607-z",
            "10.1145/3460319.3464797",
            "10.1145/3605770.3625213",
            "10.1145/3560835.3564556",
            "10.22152/programming-journal.org/2023/7/1",
            "10.1109/ms.2024.3472016",
        ),
    },
    {
        "project_id": "ar014-biomed-microbiome-ici",
        "field": "生物医学",
        "topic": "肠道微生物组与免疫检查点抑制剂治疗响应",
        "objective": "简要综合跨队列关联、潜在免疫机制和微生物干预证据的边界",
        "audience": "肿瘤免疫与微生物组研究读者",
        "dois": (
            "10.1038/s41591-022-01695-5",
            "10.1126/science.aan4236",
            "10.1186/s40169-019-0225-x",
            "10.1126/science.abc3421",
            "10.1126/science.aan3706",
            "10.1126/science.aad1329",
            "10.1016/j.neo.2017.08.004",
            "10.1186/s12885-022-10457-y",
        ),
    },
)


def _abstract(index: dict[str, list[int]] | None) -> str:
    if not index:
        return ""
    final_position = max(position for positions in index.values() for position in positions)
    words = [""] * (final_position + 1)
    for word, positions in index.items():
        for position in positions:
            words[position] = word
    return " ".join(words).replace("\ufffd", "-").strip()


def _authors(work: dict[str, Any]) -> list[str]:
    return [
        str(item.get("author", {}).get("display_name", "")).replace("\ufffd", "-")
        for item in work.get("authorships", [])
        if item.get("author", {}).get("display_name")
    ]


async def _openalex_source(client: httpx.AsyncClient, doi: str) -> dict[str, Any]:
    response = await client.get(OPENALEX + doi)
    response.raise_for_status()
    work = response.json()
    abstract = _abstract(work.get("abstract_inverted_index"))
    if len(abstract) < 120:
        raise ValueError(f"OpenAlex public abstract is too short for {doi}")
    location = work.get("primary_location") or {}
    venue = location.get("source") or {}
    return {
        "title": str(work["title"]).replace("\ufffd", "-"),
        "authors": _authors(work),
        "year": int(work["publication_year"]),
        "journal": str(venue.get("display_name") or ""),
        "doi": doi,
        "canonical_url": f"https://doi.org/{doi}",
        "evidence_url": str(work.get("id") or f"https://doi.org/{doi}"),
        "abstract": abstract,
        "evidence_scope": "public_abstract",
        "themes": [],
        "crossref_update_status": "openalex_metadata_not_retraction_checked",
    }


async def _openalex_corpus(case: dict[str, Any]) -> dict[str, Any]:
    headers = {"User-Agent": "AutoResearch/0.2 (three-domain public-abstract acceptance)"}
    async with httpx.AsyncClient(headers=headers, timeout=90, follow_redirects=True) as client:
        sources = await asyncio.gather(*(_openalex_source(client, doi) for doi in case["dois"]))
    for index, source in enumerate(sources, start=1):
        source["source_id"] = f"R{index:02d}"
    return {
        "schema_version": 1,
        "topic": case["topic"],
        "retrieved_at": datetime.now(UTC).isoformat(),
        "evidence_policy": "OpenAlex public metadata and abstract only; no full-text claim",
        "source_count": len(sources),
        "sources": sources,
    }


def _materials_corpus(case: dict[str, Any]) -> dict[str, Any]:
    source_path = (
        ROOT
        / "paper-projects"
        / "md-metal-ductile-fracture-review"
        / "02_literature"
        / "REVIEW_CORPUS.json"
    )
    existing = json.loads(source_path.read_text(encoding="utf-8"))
    selected = [dict(item) for item in existing["sources"][:8]]
    for index, source in enumerate(selected, start=1):
        source["source_id"] = f"R{index:02d}"
    return {
        "schema_version": 1,
        "topic": case["topic"],
        "retrieved_at": existing.get("retrieved_at"),
        "evidence_policy": existing.get("evidence_policy"),
        "source_count": len(selected),
        "sources": selected,
        "derived_from": source_path.relative_to(ROOT).as_posix(),
    }


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def run() -> dict[str, Any]:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    corpora: dict[str, dict[str, Any]] = {}
    for case in CASES:
        print(f"[three-domain] corpus: {case['field']}", flush=True)
        project_dir = OUTPUT_ROOT / case["project_id"]
        corpus_path = project_dir / "02_literature" / "REVIEW_CORPUS.json"
        if corpus_path.is_file():
            corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
        else:
            corpus = (
                _materials_corpus(case)
                if case.get("source") == "existing_public_abstract_corpus"
                else await _openalex_corpus(case)
            )
        if len(corpus["sources"]) < 6:
            raise RuntimeError(f"insufficient public abstracts for {case['project_id']}")
        _write_json(corpus_path, corpus)
        corpora[case["project_id"]] = corpus

    settings = Settings(
        _env_file=ROOT / ".env.local",
        LLM_TIMEOUT_SECONDS=650,
        AUTORESEARCH_PROJECTS_DIR=OUTPUT_ROOT,
        AUTORESEARCH_TEMPLATE_DIR=ROOT / "paper-projects" / "_template",
        AUTORESEARCH_DATA_DIR=ROOT / "var" / "ar014-three-domain-data",
        AUTORESEARCH_DB_PATH=ROOT / "var" / "ar014-three-domain.sqlite3",
        AUTORESEARCH_CHECKPOINT_PATH=ROOT / "var" / "ar014-three-domain-checkpoints.sqlite3",
    )
    if not settings.llm_configured or settings.llm_model.lower() != "glm-5.2":
        raise RuntimeError("three-domain acceptance requires the managed glm-5.2 profile")

    runtime = AutoResearchApplication(settings)
    results: list[dict[str, Any]] = []
    try:
        transport = httpx.ASGITransport(app=create_api(runtime))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            for case in CASES:
                print(f"[three-domain] review: {case['field']}", flush=True)
                response = await client.post(
                    "/review-runs",
                    json={
                        "project_id": case["project_id"],
                        "topic": case["topic"],
                        "objective": case["objective"],
                        "language": "zh-CN",
                        "audience": case["audience"],
                        "writing_constraints": [
                            "正文不含参考文献，控制在 3000 至 4200 个非空白字符",
                            "正文使用 5 个二级章节，必须包含摘要与结论",
                            "以机制关系和证据边界为主，避免逐篇罗列",
                        ],
                        "mode": "generate_only",
                        "idempotency_key": RUN_KEY,
                    },
                )
                payload = response.json()
                if response.status_code != 201 or payload.get("status") != "completed":
                    raise RuntimeError(
                        f"{case['project_id']} failed: HTTP {response.status_code}: {payload}"
                    )
                fetched = await client.get(f"/review-runs/{payload['review_run_id']}")
                if fetched.status_code != 200 or fetched.json() != payload:
                    raise RuntimeError(f"persisted run mismatch: {case['project_id']}")
                project_dir = OUTPUT_ROOT / case["project_id"]
                manuscript_path = project_dir / payload["artifacts"]["manuscript"]
                context_path = project_dir / payload["artifacts"]["context_memory"]
                receipt_path = project_dir / payload["artifacts"]["receipt"]
                corpus_path = project_dir / "02_literature" / "REVIEW_CORPUS.json"
                metrics = payload["quality"]["manuscript"]["metrics"]
                if not 3000 <= metrics["content_characters"] <= 4500:
                    raise RuntimeError(
                        f"short-review length gate failed for {case['project_id']}: "
                        f"{metrics['content_characters']}"
                    )
                results.append(
                    {
                        "field": case["field"],
                        "project_id": case["project_id"],
                        "topic": case["topic"],
                        "review_run_id": payload["review_run_id"],
                        "status": payload["status"],
                        "model": payload["model"],
                        "source_count": corpora[case["project_id"]]["source_count"],
                        "grounding": payload["quality"]["grounding"],
                        "manuscript_quality": payload["quality"]["manuscript"],
                        "content_characters": metrics["content_characters"],
                        "manuscript": manuscript_path.relative_to(OUTPUT_ROOT).as_posix(),
                        "corpus_sha256": _sha256(corpus_path),
                        "context_sha256": _sha256(context_path),
                        "manuscript_sha256": _sha256(manuscript_path),
                        "receipt_sha256": _sha256(receipt_path),
                    }
                )
                print(
                    f"[three-domain] completed: {case['field']} "
                    f"chars={metrics['content_characters']}",
                    flush=True,
                )
    finally:
        runtime.close()

    summary = {
        "schema_version": 1,
        "acceptance_kind": "three_domain_real_managed_llm_public_abstract_short_reviews",
        "generated_at": datetime.now(UTC).isoformat(),
        "shared_contract": "ReviewRunRequest generate_only; no domain selector",
        "provider": settings.llm_provider,
        "model": settings.llm_model,
        "results": results,
        "boundary": (
            "All prose was generated by the managed LLM from public metadata and abstracts. "
            "This validates workflow portability, not full-text systematic-review or "
            "expert quality."
        ),
    }
    _write_json(OUTPUT_ROOT / "SUMMARY.json", summary)
    report = [
        "# 三领域短综述真实验收",
        "",
        "三次运行使用同一 `ReviewRunRequest`、`generate_only` 工作流与受管 GLM，"
        "未传入领域包或领域选择参数。",
        "",
    ]
    for item in results:
        report.extend(
            [
                f"## {item['field']}：{item['topic']}",
                "",
                f"- 公开摘要来源：{item['source_count']}",
                f"- 正文非空白字符：{item['content_characters']}",
                f"- Grounding：`{item['grounding']['status']}`",
                "- Context 精确术语覆盖诊断（非 Gate）："
                f"`{item['manuscript_quality']['concept_coverage_ratio']}`",
                f"- 稿件：[`{item['manuscript']}`]({item['manuscript']})",
                "",
            ]
        )
    report.extend(
        [
            "> 边界：语料范围为公开题录与公开摘要；本验收证明跨领域工作流可运行，"
            "不等同于全文系统综述、领域专家审核或出版就绪。",
            "",
        ]
    )
    (OUTPUT_ROOT / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    return summary


if __name__ == "__main__":
    try:
        print(json.dumps(asyncio.run(run()), ensure_ascii=False, indent=2))
    except Exception:
        if OUTPUT_ROOT.exists() and not any(OUTPUT_ROOT.iterdir()):
            shutil.rmtree(OUTPUT_ROOT)
        raise
