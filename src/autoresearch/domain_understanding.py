"""Domain understanding built from bulk paper reading.

Per paper the service extracts a path analysis (paper structure, implementation
path, reasoning path, research path). Across papers it aggregates a domain
playbook: a reusable R&D workflow plus experience-library candidates. Analysis
extraction is model-driven and refuses to fabricate when no model is
configured; playbook aggregation is deterministic over stored analyses with
optional model-written guidance.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from autoresearch.contracts import (
    EvidenceGrade,
    EvidenceItem,
    EvidenceType,
    ExperienceRecord,
    KnowledgePartition,
    WikiPage,
    new_id,
    utc_now,
)
from autoresearch.workbench_contracts import TaskStatus
from autoresearch.workbench_service import WorkbenchError, WorkbenchService

STAGE_KEYS: tuple[str, ...] = (
    "problem_definition",
    "literature_review",
    "method_design",
    "implementation",
    "experiment_execution",
    "analysis",
    "validation",
    "interpretation",
    "reporting",
)

STAGE_LABELS: dict[str, str] = {
    "problem_definition": "问题定义",
    "literature_review": "文献综述",
    "method_design": "方法设计",
    "implementation": "实现构建",
    "experiment_execution": "实验执行",
    "analysis": "结果分析",
    "validation": "验证对照",
    "interpretation": "机理解释",
    "reporting": "成果报告",
}

_STAGE_SYNONYMS: dict[str, str] = {
    "problem": "problem_definition",
    "motivation": "problem_definition",
    "research_question": "problem_definition",
    "related_work": "literature_review",
    "literature": "literature_review",
    "background": "literature_review",
    "method": "method_design",
    "methods": "method_design",
    "methodology": "method_design",
    "approach": "method_design",
    "build": "implementation",
    "construct": "implementation",
    "setup": "implementation",
    "experiment": "experiment_execution",
    "experiments": "experiment_execution",
    "simulation": "experiment_execution",
    "evaluation_setup": "experiment_execution",
    "results": "analysis",
    "measurement": "analysis",
    "evaluate": "validation",
    "evaluation": "validation",
    "benchmark": "validation",
    "ablation": "validation",
    "discussion": "interpretation",
    "explain": "interpretation",
    "mechanism": "interpretation",
    "conclusion": "reporting",
    "writing": "reporting",
}

ANALYSIS_SYSTEM_PROMPT = (
    "You are the domain path analyser of AutoResearch. Analyse ONLY the supplied "
    "paper text and return exactly one JSON object with this shape: "
    '{"domain_terms": ["..."], "structure_sections": [{"name": "...", "summary": '
    '"...", "locator": "abstract"}], "implementation_path": [{"step": 1, "action": '
    '"...", "purpose": "...", "tools_or_data": "...", "locator": "abstract"}], '
    '"reasoning_path": [{"claim": "...", "basis": "...", "locator": "abstract"}], '
    '"research_path": [{"stage": "problem_definition", "action": "...", "artifact": '
    '"...", "locator": "abstract"}], "transferable_practices": ["..."]}. '
    "research_path stage MUST use only these keys: "
    + ", ".join(STAGE_KEYS)
    + ". When the text contains [Page N] markers, every locator MUST use the exact "
    '"p.N" form for a page that exists in the text; otherwise use "abstract". All '
    "paths must be non-empty JSON arrays; every claim, action, and summary must stay "
    "grounded in the supplied text without outside knowledge."
)

PLAYBOOK_SYSTEM_PROMPT = (
    "You are the domain playbook synthesiser of AutoResearch. You receive aggregated "
    "path-analysis statistics for one research domain. Return exactly one JSON object: "
    '{"domain_summary": "...", "workflow_rationale": "...", "stage_guidance": '
    '{"stage_key": "guidance for that stage"}, "caveats": ["..."]}. stage_guidance '
    "keys MUST be stage keys from the supplied statistics only. Do not invent papers, "
    "numbers, or practices that are not present in the statistics."
)


def _normalize_stage(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(raw).strip().lower()).strip("_")
    if not slug:
        return "unspecified"
    return _STAGE_SYNONYMS.get(slug, slug)


def _normalize_practice(raw: str) -> str:
    text = re.sub(r"\s+", " ", str(raw).strip())
    return text[:1000]


class DomainUnderstandingService:
    """Bulk-reading domain understanding: per-paper paths, cross-paper playbook."""

    def __init__(self, workbench: WorkbenchService):
        self.workbench = workbench
        self.store = workbench.store
        self.settings = workbench.settings
        self.projects = workbench.projects
        self.evidence = workbench.evidence
        self.experiences = workbench.application.experiences
        self.knowledge = workbench.application.knowledge

    @property
    def llm(self):
        return self.workbench.llm

    # ------------------------------------------------------------------ helpers

    def _paper_source(self, raw: dict[str, Any]) -> tuple[str, str, list[int]]:
        """Return (source_text, locator_mode, available_pages) for a paper record."""
        source_text = str(raw.get("abstract", "")).strip()
        locator_mode = "abstract"
        available_pages: list[int] = []
        full_path = raw.get("full_text_path")
        if full_path:
            from pathlib import Path

            path = Path(str(full_path)).resolve()
            project_root = self.projects.project_path(str(raw["project_id"]))
            if path.is_file() and path.is_relative_to(project_root):
                source_text = path.read_text(encoding="utf-8", errors="replace")[:120000]
                locator_mode = "full_text"
                available_pages = sorted(
                    {
                        int(value)
                        for value in re.findall(r"\[Page\s+(\d+)\]", source_text)
                    }
                )
        return source_text, locator_mode, available_pages

    def _valid_locator(self, value: str, locator_mode: str, available_pages: list[int]) -> bool:
        text = str(value).strip()
        if locator_mode == "abstract":
            return text.lower() == "abstract"
        match = re.fullmatch(r"p\.(\d+)", text)
        return bool(match) and int(match.group(1)) in available_pages

    @staticmethod
    def _bounded(value: Any, limit: int) -> str:
        return str(value).strip()[:limit]

    def _validate_analysis(
        self,
        response: dict[str, Any],
        *,
        locator_mode: str,
        available_pages: list[int],
    ) -> dict[str, Any]:
        def check_locator(entry: dict[str, Any]) -> bool:
            return self._valid_locator(entry.get("locator", ""), locator_mode, available_pages)

        sections_raw = [
            item
            for item in response.get("structure_sections", [])
            if isinstance(item, dict) and check_locator(item)
        ]
        sections = [
            {
                "name": self._bounded(item.get("name", "section"), 200),
                "summary": self._bounded(item.get("summary", ""), 1000),
                "locator": str(item["locator"]).strip(),
            }
            for item in sections_raw
            if self._bounded(item.get("name", ""), 200)
            and self._bounded(item.get("summary", ""), 1000)
        ][:12]

        implementation_raw = [
            item
            for item in response.get("implementation_path", [])
            if isinstance(item, dict) and check_locator(item)
        ]
        implementation = [
            {
                "step": index + 1,
                "action": self._bounded(item.get("action", ""), 1000),
                "purpose": self._bounded(item.get("purpose", ""), 1000),
                "tools_or_data": self._bounded(item.get("tools_or_data", ""), 500),
                "locator": str(item["locator"]).strip(),
            }
            for index, item in enumerate(implementation_raw)
            if self._bounded(item.get("action", ""), 1000)
        ][:12]

        reasoning_raw = [
            item
            for item in response.get("reasoning_path", [])
            if isinstance(item, dict) and check_locator(item)
        ]
        reasoning = [
            {
                "claim": self._bounded(item.get("claim", ""), 1000),
                "basis": self._bounded(item.get("basis", ""), 1000),
                "locator": str(item["locator"]).strip(),
            }
            for item in reasoning_raw
            if self._bounded(item.get("claim", ""), 1000)
            and self._bounded(item.get("basis", ""), 1000)
        ][:12]

        research_raw = [
            item
            for item in response.get("research_path", [])
            if isinstance(item, dict) and check_locator(item)
        ]
        research = [
            {
                "stage": _normalize_stage(item.get("stage", "")),
                "action": self._bounded(item.get("action", ""), 1000),
                "artifact": self._bounded(item.get("artifact", ""), 500),
                "locator": str(item["locator"]).strip(),
            }
            for item in research_raw
            if self._bounded(item.get("action", ""), 1000)
        ][:12]

        if not (sections and implementation and reasoning and research):
            raise ValueError("path analysis was incomplete or had invalid locators")

        terms = self.workbench._string_list(response.get("domain_terms"), limit=30)
        practices = self.workbench._string_list(
            response.get("transferable_practices"), limit=10
        )
        return {
            "domain_terms": terms,
            "structure_sections": sections,
            "implementation_path": implementation,
            "reasoning_path": reasoning,
            "research_path": research,
            "transferable_practices": practices,
        }

    # ---------------------------------------------------------------- analysis

    def list_analyses(self, project_id: str) -> list[dict[str, Any]]:
        self.workbench._project(project_id)
        return self.store.list("domain_path_analysis", project_id=project_id)

    def analyze_papers(
        self,
        project_id: str,
        paper_ids: list[str],
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self.workbench._project(project_id)
        self.workbench._require_llm()

        def create() -> dict[str, Any]:
            existing = {
                record["paper_id"]: record
                for record in self.list_analyses(project_id)
            }
            results: list[dict[str, Any]] = []
            failures: list[dict[str, Any]] = []
            for paper_id in paper_ids:
                if paper_id in existing:
                    results.append(
                        {
                            "paper_id": paper_id,
                            "analysis_id": existing[paper_id]["analysis_id"],
                            "reused": True,
                        }
                    )
                    continue
                try:
                    analysis = self._analyze_one(project_id, paper_id)
                except WorkbenchError as exc:
                    failures.append(
                        {
                            "paper_id": paper_id,
                            "code": exc.code,
                            "message": exc.message,
                        }
                    )
                    continue
                except Exception as exc:  # noqa: BLE001 - per-paper isolation
                    failures.append(
                        {
                            "paper_id": paper_id,
                            "code": "analysis_invalid",
                            "message": str(exc)[:300],
                        }
                    )
                    continue
                results.append(
                    {
                        "paper_id": paper_id,
                        "analysis_id": analysis["analysis_id"],
                        "reused": False,
                    }
                )
            if not results and failures:
                raise WorkbenchError(
                    status_code=422,
                    code="domain_analysis_failed",
                    message="没有论文完成领域路径分析。",
                    retryable=True,
                    resolution="检查模型输出与论文文本后重试。",
                    details={"failures": failures[:5]},
                )
            self.store.append_event(
                "domain.analyzed",
                {
                    "requested": len(paper_ids),
                    "analyzed": len([r for r in results if not r["reused"]]),
                    "reused": len([r for r in results if r["reused"]]),
                    "failed": len(failures),
                },
                project_id=project_id,
                actor="paper_reader",
            )
            return {"analyses": results, "failures": failures}

        return self.workbench._idempotent(
            f"v2:domain-analysis:{project_id}", idempotency_key, create
        )

    def _analyze_one(self, project_id: str, paper_id: str) -> dict[str, Any]:
        raw = self.store.get("paper", paper_id)
        if raw is None or raw.get("project_id") != project_id:
            raise WorkbenchError(
                status_code=404,
                code="paper_not_found",
                message=f"论文 {paper_id} 不在当前项目中。",
            )
        run = self.workbench._run(project_id, "domain_analysis", {"paper_id": paper_id})
        try:
            source_text, locator_mode, available_pages = self._paper_source(raw)
            if not source_text:
                raise ValueError("paper has no readable text")
            response = self.llm.complete_json(
                system=ANALYSIS_SYSTEM_PROMPT,
                user=f"Paper title: {raw['title']}\nText:\n{source_text}",
            )
            if not isinstance(response, dict):
                raise ValueError("analysis response was not an object")
            validated = self._validate_analysis(
                response,
                locator_mode=locator_mode,
                available_pages=available_pages,
            )
            first_claim = validated["reasoning_path"][0]["claim"]
            full_text_used = locator_mode == "full_text"
            evidence = self.evidence.add(
                EvidenceItem(
                    project_id=project_id,
                    evidence_type=EvidenceType.PAPER,
                    grade=EvidenceGrade.E2 if full_text_used else EvidenceGrade.E1,
                    title=f"Domain path analysis: {raw['title']}",
                    claim=first_claim[:300],
                    source_uri=raw.get("url") or raw.get("full_text_path"),
                    source_id=paper_id,
                    locator=", ".join(
                        dict.fromkeys(
                            entry["locator"] for entry in validated["research_path"]
                        )
                    ),
                    checksum=raw.get("full_text_checksum"),
                    independent_source=raw.get("doi")
                    or raw.get("url")
                    or paper_id,
                    metadata={
                        "model": self.settings.llm_model,
                        "full_text_used": full_text_used,
                    },
                ),
                actor="paper_reader",
            )
            analysis = {
                "analysis_id": new_id("danalysis"),
                "project_id": project_id,
                "paper_id": paper_id,
                "paper_title": raw["title"],
                "source": locator_mode,
                **validated,
                "evidence_ids": [evidence.evidence_id],
                "confidence": 0.75 if full_text_used else 0.5,
                "created_at": utc_now().isoformat(),
            }
            self.store.put(
                "domain_path_analysis",
                analysis["analysis_id"],
                analysis,
                project_id=project_id,
                partition="papers",
            )
            self._write_analysis_page(analysis)
            self.workbench._finish_run(
                run,
                status=TaskStatus.COMPLETED,
                result_ref=analysis["analysis_id"],
            )
            return analysis
        except Exception as exc:
            self.workbench._finish_run(
                run,
                status=TaskStatus.BLOCKED,
                blocker=f"领域路径分析失败：{type(exc).__name__}",
            )
            if isinstance(exc, WorkbenchError):
                raise
            raise WorkbenchError(
                status_code=422,
                code="domain_analysis_invalid",
                message="模型输出没有形成可定位、可验证的领域路径分析。",
                retryable=True,
                resolution="检查论文文本与模型结构化输出后重试。",
                details={"run_id": run.run_id, "error_type": type(exc).__name__},
            ) from exc

    def _write_analysis_page(self, analysis: dict[str, Any]) -> None:
        sections = "; ".join(
            f"{entry['name']}({entry['locator']})" for entry in analysis["structure_sections"]
        )
        implementation = " -> ".join(
            entry["action"] for entry in analysis["implementation_path"]
        )
        reasoning = " -> ".join(
            entry["claim"] for entry in analysis["reasoning_path"]
        )
        research = " -> ".join(
            entry["stage"] for entry in analysis["research_path"]
        )
        self.knowledge.add_page(
            WikiPage(
                page_id=analysis["analysis_id"],
                project_id=analysis["project_id"],
                partition=KnowledgePartition.PAPERS,
                title=f"Domain path analysis: {analysis['paper_title']}",
                body=(
                    f"Structure: {sections}\n"
                    f"Implementation path: {implementation}\n"
                    f"Reasoning path: {reasoning}\n"
                    f"Research path: {research}\n"
                    f"Practices: {'; '.join(analysis['transferable_practices'])}"
                ),
                tags=["domain_analysis", "path_analysis"],
                evidence_ids=analysis["evidence_ids"],
                level=1,
            )
        )

    # ---------------------------------------------------------------- playbook

    def latest_playbook(self, project_id: str) -> dict[str, Any]:
        self.workbench._project(project_id)
        playbooks = self.store.list("domain_playbook", project_id=project_id)
        if not playbooks:
            raise WorkbenchError(
                status_code=404,
                code="playbook_not_found",
                message="该项目还没有固化的领域研发工作流。",
                resolution="先完成批量路径分析，再调用 playbook 生成。",
            )
        return playbooks[-1]

    def create_playbook(
        self,
        project_id: str,
        title: str,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self.workbench._project(project_id)

        def create() -> dict[str, Any]:
            analyses = self.list_analyses(project_id)
            if not analyses:
                raise WorkbenchError(
                    status_code=409,
                    code="no_analyses",
                    message="还没有任何论文路径分析，无法固化领域工作流。",
                    resolution="先对至少一篇论文执行领域路径分析。",
                )
            run = self.workbench._run(project_id, "domain_playbook", {"title": title})
            try:
                playbook = self._aggregate(project_id, title, analyses)
                self.workbench._finish_run(
                    run,
                    status=TaskStatus.COMPLETED,
                    result_ref=playbook["playbook_id"],
                )
                return playbook
            except Exception as exc:
                self.workbench._finish_run(
                    run,
                    status=TaskStatus.BLOCKED,
                    blocker=f"领域工作流固化失败：{type(exc).__name__}",
                )
                raise

        return self.workbench._idempotent(
            f"v2:domain-playbook:{project_id}", idempotency_key, create
        )

    def _aggregate(
        self,
        project_id: str,
        title: str,
        analyses: list[dict[str, Any]],
    ) -> dict[str, Any]:
        paper_count = len(analyses)
        stage_counter: Counter[str] = Counter()
        stage_actions: dict[str, list[str]] = {}
        stage_artifacts: dict[str, set[str]] = {}
        practice_counter: Counter[str] = Counter()
        practice_sources: dict[str, list[str]] = {}
        practice_stages: dict[str, Counter[str]] = {}
        term_counter: Counter[str] = Counter()
        full_text_any = False

        for analysis in analyses:
            if analysis.get("source") == "full_text":
                full_text_any = True
            for entry in analysis["research_path"]:
                stage = entry["stage"]
                stage_counter[stage] += 1
                stage_actions.setdefault(stage, []).append(entry["action"])
                if entry.get("artifact"):
                    stage_artifacts.setdefault(stage, set()).add(entry["artifact"])
                for practice in analysis.get("transferable_practices", []):
                    practice_stages.setdefault(practice, Counter())[stage] += 1
            for practice in analysis.get("transferable_practices", []):
                practice_counter[practice] += 1
                practice_sources.setdefault(practice, []).append(analysis["analysis_id"])
            for term in analysis.get("domain_terms", []):
                term_counter[term.lower()] += 1

        ordered_stages = [
            stage
            for stage in STAGE_KEYS
            if stage in stage_counter
        ] + sorted(
            (stage for stage in stage_counter if stage not in STAGE_KEYS),
            key=lambda stage: (-stage_counter[stage], stage),
        )
        workflow_stages: list[dict[str, Any]] = []
        for stage in ordered_stages:
            actions = stage_actions.get(stage, [])
            top_actions = [
                action
                for action, _ in Counter(actions).most_common(3)
            ]
            workflow_stages.append(
                {
                    "stage": stage,
                    "label": STAGE_LABELS.get(stage, stage),
                    "frequency": stage_counter[stage],
                    "share": round(stage_counter[stage] / max(paper_count, 1), 2),
                    "representative_actions": top_actions,
                    "artifacts": sorted(stage_artifacts.get(stage, set()))[:6],
                }
            )

        practices = [
            {
                "practice": practice,
                "frequency": count,
                "source_analysis_ids": list(dict.fromkeys(practice_sources[practice]))[
                    :10
                ],
            }
            for practice, count in practice_counter.most_common(12)
        ]
        domain_terms = [
            {"term": term, "frequency": count}
            for term, count in term_counter.most_common(20)
        ]

        experience_ids, experience_report = self._solidify_experiences(
            project_id,
            practices,
            paper_count=paper_count,
            grade=EvidenceGrade.E2 if full_text_any else EvidenceGrade.E1,
            practice_stages=practice_stages,
            stage_counter=stage_counter,
        )

        aggregated = {
            "paper_count": paper_count,
            "workflow_stages": [
                {key: stage[key] for key in stage}
                for stage in workflow_stages
            ],
            "practices": practices,
            "domain_terms": domain_terms,
        }
        summary_mode = "deterministic"
        summary, rationale, guidance, caveats = self._playbook_summary(
            aggregated, title
        )
        if self.llm.available:
            try:
                response = self.llm.complete_json(
                    system=PLAYBOOK_SYSTEM_PROMPT,
                    user=json.dumps(aggregated, ensure_ascii=False),
                )
                if isinstance(response, dict):
                    candidate_summary = self._bounded(
                        response.get("domain_summary", ""), 2000
                    )
                    if candidate_summary:
                        summary = candidate_summary
                    candidate_rationale = self._bounded(
                        response.get("workflow_rationale", ""), 2000
                    )
                    if candidate_rationale:
                        rationale = candidate_rationale
                    raw_guidance = response.get("stage_guidance")
                    if isinstance(raw_guidance, dict):
                        guidance = {
                            stage: self._bounded(text, 1000)
                            for stage, text in raw_guidance.items()
                            if stage in stage_counter and self._bounded(text, 1000)
                        }
                    caveats = self.workbench._string_list(
                        response.get("caveats"), limit=6
                    )
                    summary_mode = "deterministic+llm"
            except Exception:  # noqa: BLE001 - enrichment is best-effort
                self.store.append_event(
                    "domain.playbook_llm_skipped",
                    {"reason": "llm_enrichment_failed"},
                    project_id=project_id,
                    actor="paper_reader",
                )
        for stage_entry in workflow_stages:
            stage_entry["guidance"] = guidance.get(stage_entry["stage"], "")

        playbook = {
            "playbook_id": new_id("playbook"),
            "project_id": project_id,
            "title": title,
            "version": len(self.store.list("domain_playbook", project_id=project_id)) + 1,
            "analysis_ids": [analysis["analysis_id"] for analysis in analyses][:100],
            "paper_count": paper_count,
            "aggregation": summary_mode,
            "domain_summary": summary,
            "workflow_rationale": rationale,
            "workflow_stages": workflow_stages,
            "caveats": caveats,
            "practices": practices,
            "domain_terms": domain_terms,
            "experience_candidate_ids": experience_ids,
            "experience_report": experience_report,
            "evidence_ids": list(
                dict.fromkeys(
                    evidence_id
                    for analysis in analyses
                    for evidence_id in analysis.get("evidence_ids", [])
                )
            )[:12],
            "created_at": utc_now().isoformat(),
        }
        self.store.put(
            "domain_playbook",
            playbook["playbook_id"],
            playbook,
            project_id=project_id,
            partition="knowledge",
        )
        self.knowledge.add_page(
            WikiPage(
                page_id=playbook["playbook_id"],
                project_id=project_id,
                partition=KnowledgePartition.KNOWLEDGE,
                title=f"Domain playbook: {title}",
                body=(
                    f"{summary}\nStages: "
                    + " -> ".join(stage["stage"] for stage in workflow_stages)
                    + "\nPractices: "
                    + "; ".join(practice["practice"] for practice in practices[:6])
                ),
                tags=["domain_playbook", "workflow", "experience"],
                evidence_ids=playbook["evidence_ids"],
                level=2,
            )
        )
        self.store.append_event(
            "domain.playbook_created",
            {
                "playbook_id": playbook["playbook_id"],
                "version": playbook["version"],
                "paper_count": paper_count,
                "experience_candidates": len(experience_ids),
            },
            project_id=project_id,
            actor="paper_reader",
        )
        return playbook

    def _solidify_experiences(
        self,
        project_id: str,
        practices: list[dict[str, Any]],
        *,
        paper_count: int,
        grade: EvidenceGrade,
        practice_stages: dict[str, Counter[str]],
        stage_counter: Counter[str],
    ) -> tuple[list[str], list[dict[str, Any]]]:
        """Register recurring practices as experience candidates (never promoted)."""
        experience_ids: list[str] = []
        report: list[dict[str, Any]] = []
        existing = self.store.list("experience", project_id=project_id)
        by_technique = {
            record.get("technique", "").strip().casefold(): record
            for record in existing
        }
        for practice_entry in practices:
            practice = practice_entry["practice"]
            recurrence = practice_entry["frequency"]
            if recurrence < 2 or len(experience_ids) >= 8:
                continue
            top_stage, _ = practice_stages.get(practice, Counter()).most_common(1)[0]
            stage_label = STAGE_LABELS.get(top_stage, top_stage)
            stage_share = round(stage_counter.get(top_stage, 0) / max(paper_count, 1), 2)
            key = practice.casefold()
            source_ids = practice_entry["source_analysis_ids"]
            source_evidence = [
                evidence_id
                for analysis_id in source_ids
                for analysis in self.list_analyses(project_id)
                if analysis["analysis_id"] == analysis_id
                for evidence_id in analysis.get("evidence_ids", [])
            ][:10]
            if key in by_technique:
                previous = by_technique[key]
                updated = ExperienceRecord.model_validate(previous).model_copy(
                    update={
                        "recurrence_count": max(
                            previous.get("recurrence_count", 1), recurrence
                        ),
                        "evidence_ids": list(
                            dict.fromkeys(
                                previous.get("evidence_ids", []) + source_evidence
                            )
                        )[:12],
                    }
                )
                record = self.experiences.record(updated)
                report.append(
                    {
                        "experience_id": record.experience_id,
                        "technique": practice,
                        "recurrence_count": record.recurrence_count,
                        "updated": True,
                    }
                )
            else:
                record = self.experiences.record(
                    ExperienceRecord(
                        project_id=project_id,
                        problem=(
                            f"领域研发工作流「{stage_label}」阶段的可复用做法"
                            f"（该阶段出现于 {stage_share:.0%} 的已分析论文）"
                        ),
                        technique=practice,
                        outcome=(
                            f"该做法出现在 {recurrence}/{paper_count} 篇已分析论文的"
                            "路径分析中；作为经验候选，须经审核与人工双批准后晋级。"
                        ),
                        grade=grade,
                        recurrence_count=recurrence,
                        evidence_ids=source_evidence,
                    )
                )
                by_technique[key] = record.model_dump(mode="json")
                report.append(
                    {
                        "experience_id": record.experience_id,
                        "technique": practice,
                        "recurrence_count": recurrence,
                        "updated": False,
                    }
                )
            experience_ids.append(record.experience_id)
        return experience_ids, report

    @staticmethod
    def _playbook_summary(
        aggregated: dict[str, Any], title: str
    ) -> tuple[str, str, dict[str, str], list[str]]:
        stages = aggregated["workflow_stages"]
        stage_text = " → ".join(
            f"{stage['label']}({stage['frequency']}/{aggregated['paper_count']})"
            for stage in stages[:6]
        )
        top_practice = aggregated["practices"][0] if aggregated["practices"] else None
        summary = (
            f"「{title}」基于 {aggregated['paper_count']} 篇论文的路径分析固化。"
            f"领域研发主路径：{stage_text}。"
            + (
                f"最高频可复用做法：{top_practice['practice']}"
                f"（{top_practice['frequency']} 篇）。"
                if top_practice
                else ""
            )
            + "所有模式均可回溯到逐篇路径分析及其证据。"
        )
        rationale = (
            "阶段排序由固定研究阶段词表与出现频次决定；做法与术语由逐篇分析聚合，"
            "不含任何模型外部知识。经验候选仅在出现于至少两篇论文时登记，"
            "晋级仍需审核与人工双批准。"
        )
        return summary, rationale, {}, []
