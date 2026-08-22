from __future__ import annotations

import re
from pathlib import Path

from autoresearch.contracts import (
    EvidenceGrade,
    EvidenceType,
    InnovationCandidate,
    Manuscript,
    PaperRecord,
    ReadingCard,
)
from autoresearch.evidence import EvidenceService
from autoresearch.llm import LLMService
from autoresearch.storage import RecordStore


class WritingService:
    def __init__(
        self,
        store: RecordStore,
        evidence: EvidenceService,
        projects_dir: Path,
        llm: LLMService,
    ):
        self.store = store
        self.evidence = evidence
        self.projects_dir = projects_dir.resolve()
        self.llm = llm

    @staticmethod
    def _citations(cards: list[ReadingCard]) -> str:
        if not cards:
            return "尚无可引用阅读卡。"
        return "\n".join(
            f"- [{card.paper_id}] {card.findings[0]} (locator: {', '.join(card.locators[:3])})"
            for card in cards
        )

    def get(self, manuscript_id: str) -> Manuscript | None:
        raw = self.store.get("manuscript", manuscript_id)
        return Manuscript.model_validate(raw) if raw else None

    @staticmethod
    def _is_metal_damage_idea(idea: str) -> bool:
        normalized = idea.casefold()
        has_md = "分子动力学" in normalized or "molecular dynamics" in normalized
        has_damage = any(
            term in normalized
            for term in (
                "金属",
                "韧性损伤",
                "位错",
                "空洞",
                "metal",
                "ductile",
                "dislocation",
                "void",
            )
        )
        return has_md and has_damage

    @staticmethod
    def _metal_damage_sections(
        *,
        citations: str,
        innovation_text: str,
        references: str,
        results: str,
        gaps: list[str],
        has_experiment_evidence: bool,
    ) -> dict[str, str]:
        result_status = (
            results
            if has_experiment_evidence
            else (
                "当前没有可追溯的真实分子动力学实验结果。本节不填入推测数值。"
                "真实数据导入后，将依次报告多随机种子应力—应变响应、位错事件、"
                "空洞形核与长大事件、晶格无序事件，以及各事件相对峰值应力和持续"
                "承载下降起点的应变间隔。"
            )
        )
        gap_text = "\n".join(f"- {gap}" for gap in gaps) or "当前没有登记的证据缺口。"
        return {
            "Abstract": (
                "金属韧性损伤伴随整体承载响应与多种原子尺度缺陷的共同演化。"
                "本文建立面向拉伸分子动力学轨迹的时序分析框架，在材料、晶体取向、"
                "势函数、温度、应变率、尺寸、边界条件、初始缺陷和随机种子均被登记"
                "的前提下，同步比较应力—应变响应、位错密度、空洞体积分数和晶格无序"
                "指标。研究以峰值应力、持续承载下降和半峰值承载为力学事件，以可重复"
                "的缺陷指标变化为微观事件，并通过多随机种子、缺陷、尺寸、晶向和势函数"
                "对照限制机制解释。当前稿件只把带有效来源和运行谱系的真实结果写入结果"
                "章节；synthetic fixture 仅用于软件验证。"
            ),
            "Introduction": (
                "金属在拉伸载荷下从弹性响应进入塑性变形和失稳时，位错活动、局部"
                "晶格无序、空洞形核与长大可能发生在不同阶段。应力—应变曲线能够标识"
                "整体屈服、峰值与峰后下降，却不能单独说明微观缺陷何时出现，也不能把"
                "相伴变化直接解释为主导机制。\n\n"
                "本研究关注位错活动、空洞演化、晶格无序与承载下降在统一应变轴上的"
                "先后次序。事件次序需要跨独立运行重复，并通过缺陷、晶向、尺寸、温度、"
                "应变率或势函数对照检验。所有结论均限定于登记的材料、势函数、尺度、"
                "边界和加载条件，不从原子尺度模拟直接外推到宏观构件。"
            ),
            "Related Work": (
                f"{citations}\n\n"
                "当前相关工作只采用已登记阅读卡及其 locator。题录或摘要能够支持候选"
                "筛选，但不能替代许可全文，也不足以确认统一时序分析是否构成未被覆盖的"
                "研究创新。最近似工作和区别特征需要在全文阅读与反检索后确定。"
            ),
            "Research Questions and Hypotheses": (
                "研究问题是：在给定模拟条件下，位错、空洞和晶格无序事件分别先于还是"
                "后于峰值应力与持续承载下降；改变关键条件后，该顺序是否保持一致。候选"
                "假设包括位错活动先于明显承载下降、空洞体积分数持续增加与峰后下降相关，"
                "以及晶格无序可作为局部损伤的辅助指标。若事件顺序不能重复、缺陷对照无"
                "稳定差异，或无序指标主要由温控和边界伪影驱动，相应假设应被削弱或否定。"
            ),
            "Proposed Contribution": innovation_text,
            "Method": (
                "每次运行登记材料与晶向、势函数版本、模型尺寸、边界、初始缺陷、温度、"
                "应变率、时间步长、平衡和加载流程、输出步长、随机种子及软件环境。轨迹"
                "后处理把应力、位错密度、空洞体积分数和晶格无序映射到同一应变序列。\n\n"
                "峰值应力事件取序列最大应力点；持续承载下降起点取峰值之后首次不高于峰值"
                "95%的点；半峰值承载事件取峰值之后首次不高于峰值50%的点。输入必须满足"
                "应变严格递增、数值有限并至少含一种缺陷观测。每次分析保存 RunManifest、"
                "输入输出 checksum、状态和 lineage；失败运行不生成结果证据。"
            ),
            "Experimental Design": (
                "基准组采用预先锁定的单一材料与加载协议，并包含多个独立随机种子。对照"
                "矩阵分别改变初始缺陷、晶体取向、温度、应变率、模型尺寸和势函数；无法"
                "保持其余条件一致时，不作单因素归因。结果同时报告单次序列、运行间离散性、"
                "事件顺序和关键构型。独立复验需要核对输入、环境、关键事件与输出校验和，"
                "不能用补跑覆盖失败记录。"
            ),
            "Results": result_status,
            "Discussion": (
                "事件领先只支持时序关系，不自动证明因果。机制解释还需要空间共同定位、"
                "独立重复和针对性对照，并检查采样间隔、阈值、温控、自由表面和势函数"
                "敏感性。当前证据缺口如下：\n"
                f"{gap_text}"
            ),
            "Limitations": (
                "在真实材料、势函数、轨迹、全文证据和独立复验尚未登记时，稿件不能报告"
                "材料强度、损伤起始应变或普适机理。当前基础后处理还需要用真实轨迹验证"
                "微观事件判据、空间共同定位和不确定性表达。"
            ),
            "Conclusion": (
                "本文形成了金属韧性损伤的可复验时序分析框架，并规定了力学事件、缺陷"
                "观测、对照矩阵与证据谱系。最终机理结论必须由带来源校验和的真实分子"
                "动力学结果、独立复验和文献审核共同支持；未满足这些条件时，稿件保持"
                "研究论证稿状态。"
            ),
            "References": references or "尚无参考文献。",
        }

    def draft(
        self,
        project_id: str,
        idea: str,
        papers: list[PaperRecord],
        cards: list[ReadingCard],
        innovations: list[InnovationCandidate],
        evidence_ids: list[str],
    ) -> Manuscript:
        evidence = self.evidence.resolve(evidence_ids)
        experiment_evidence = [
            item
            for item in evidence
            if item.evidence_type == EvidenceType.EXPERIMENT
            and item.grade in {EvidenceGrade.E2, EvidenceGrade.E3}
            and item.valid
        ]
        synthetic_execution = [
            item
            for item in evidence
            if item.evidence_type == EvidenceType.EXPERIMENT
            and item.metadata.get("data_classification") == "synthetic_fixture"
            and item.valid
        ]
        gaps: list[str] = []
        if not experiment_evidence:
            gaps.append("缺少可追溯实验结果；Results 只能保留待填占位，不得声称性能提升。")
        if len(cards) < 2:
            gaps.append("阅读卡不足两篇，相关工作覆盖度尚未闭环。")
        if not innovations:
            gaps.append("尚无经阅读 Agent 形成的创新候选。")
        if synthetic_execution and not experiment_evidence:
            gaps.append(
                "当前执行结果来自 synthetic_fixture，只能验证软件链路，不能作为真实 MD 机理结论。"
            )

        innovation_text = (
            "\n".join(
                f"- {item.statement}（状态：{item.status.value}；验证：{item.falsification_test}）"
                for item in innovations
            )
            or "尚未形成创新候选。"
        )
        references = "\n".join(
            f"- [{paper.paper_id}] {paper.title}. {paper.year or 'n.d.'}. "
            f"{paper.doi or paper.url or paper.source}"
            for paper in papers
        )
        results = (
            "\n".join(f"- {item.claim} [{item.evidence_id}]" for item in experiment_evidence)
            if experiment_evidence
            else "当前没有可追溯的真实实验结果；本节不填入推测数值。"
        )
        if self._is_metal_damage_idea(idea):
            title = "基于分子动力学的金属韧性损伤演化分析：位错活动、空洞演化与承载失稳的时序关联"
            sections = self._metal_damage_sections(
                citations=self._citations(cards),
                innovation_text=innovation_text,
                references=references,
                results=results,
                gaps=gaps,
                has_experiment_evidence=bool(experiment_evidence),
            )
        else:
            title = f"Research draft: {idea[:100]}"
            sections = {
                "Abstract": (
                    "本稿是证据约束的研究草稿。研究目标、方法和结果须在对应 Gate "
                    "通过后才能升级为可发布表述。"
                ),
                "Introduction": idea,
                "Related Work": self._citations(cards),
                "Proposed Contribution": innovation_text,
                "Method": (
                    "方法由工作包驱动；每项实现、数据、基线与消融均需产出带校验信息的证据。"
                ),
                "Experiments": ("执行计划应记录环境、输入、版本、指标、随机性与失败结果。"),
                "Results": results,
                "Discussion": "\n".join(gaps) or "当前已登记的主要证据缺口为空。",
                "Conclusion": (
                    "仅总结已由证据支持的内容；创新性与外部发布仍由审核和人工门禁控制。"
                ),
                "References": references or "尚无参考文献。",
            }
        manuscript = Manuscript(
            project_id=project_id,
            title=title,
            sections=sections,
            evidence_ids=[item.evidence_id for item in evidence if item.valid],
            unresolved_gaps=gaps,
            release_ready=False,
        )
        self.store.put(
            "manuscript",
            manuscript.manuscript_id,
            manuscript,
            project_id=project_id,
            partition="projects",
        )
        self.store.append_event(
            "manuscript.drafted",
            {
                "manuscript_id": manuscript.manuscript_id,
                "unresolved_gaps": gaps,
            },
            project_id=project_id,
            actor="writer",
        )
        self.write_project_file(manuscript)
        return manuscript

    @staticmethod
    def _numbers(text: str) -> set[str]:
        return set(re.findall(r"(?<!\w)\d+(?:\.\d+)?%?(?!\w)", text))

    def revise(
        self,
        manuscript_id: str,
        instructions: str,
        *,
        mode: str,
    ) -> Manuscript:
        raw = self.store.get("manuscript", manuscript_id)
        if raw is None:
            raise KeyError(manuscript_id)
        source = Manuscript.model_validate(raw)
        sections = dict(source.sections)
        revision_note = "Deterministic local revision; no new factual claim was added."

        if self.llm.available:
            try:
                result = self.llm.complete_json(
                    system=(
                        "Revise academic prose only. Preserve section names, evidence strength, "
                        "citation IDs, uncertainty, and all result placeholders. Return JSON with "
                        "a 'sections' object. Do not add numbers, references, or claims."
                    ),
                    user=(
                        f"Mode: {mode}\nInstructions: {instructions}\n"
                        f"Sections: {source.model_dump_json()}"
                    ),
                )
                proposed = result.get("sections") if result else None
                if isinstance(proposed, dict) and set(proposed) == set(sections):
                    before = "\n".join(sections.values())
                    after = "\n".join(str(proposed[key]) for key in sections)
                    if self._numbers(after) - self._numbers(before):
                        raise ValueError("revision introduced unsupported numeric tokens")
                    sections = {key: str(proposed[key]) for key in sections}
                    revision_note = "Managed LLM prose revision passed structural safeguards."
            except Exception as exc:
                revision_note = (
                    f"Managed LLM revision was discarded ({type(exc).__name__}); "
                    "deterministic fallback used."
                )

        sections = {
            heading: "\n".join(line.rstrip() for line in body.splitlines()).strip()
            for heading, body in sections.items()
        }
        sections["Revision Notes"] = (
            f"Mode: {mode}. Requested change: {instructions}. {revision_note}"
        )
        revised = Manuscript(
            project_id=source.project_id,
            title=source.title,
            sections=sections,
            evidence_ids=source.evidence_ids,
            unresolved_gaps=source.unresolved_gaps,
            release_ready=False,
            parent_manuscript_id=source.manuscript_id,
            revision_note=revision_note,
        )
        self.store.put(
            "manuscript",
            revised.manuscript_id,
            revised,
            project_id=revised.project_id,
            partition="projects",
        )
        self.store.append_event(
            "manuscript.revised",
            {
                "manuscript_id": revised.manuscript_id,
                "parent_manuscript_id": source.manuscript_id,
                "mode": mode,
            },
            project_id=revised.project_id,
            actor="writer",
        )
        self.write_project_file(
            revised,
            filename=f"MANUSCRIPT_REVISION_{revised.manuscript_id}.md",
        )
        return revised

    def write_project_file(
        self,
        manuscript: Manuscript,
        *,
        filename: str = "MANUSCRIPT_DRAFT.md",
    ) -> Path | None:
        project_dir = (self.projects_dir / manuscript.project_id).resolve()
        if not project_dir.is_relative_to(self.projects_dir) or not project_dir.is_dir():
            return None
        output = project_dir / "05_writing" / filename
        output.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"# {manuscript.title}", ""]
        for heading, body in manuscript.sections.items():
            lines.extend([f"## {heading}", "", body, ""])
        if manuscript.unresolved_gaps:
            lines.extend(
                ["## Unresolved Evidence Gaps", ""]
                + [f"- {gap}" for gap in manuscript.unresolved_gaps]
                + [""]
            )
        output.write_text("\n".join(lines), encoding="utf-8")
        return output
