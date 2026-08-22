from __future__ import annotations

from dataclasses import dataclass

from autoresearch.contracts import WorkPackage


@dataclass(frozen=True)
class ResearchDomainProfile:
    profile_id: str
    name: str
    keywords: tuple[str, ...]
    research_questions: tuple[str, ...]
    variables: tuple[str, ...]
    falsification_tests: tuple[str, ...]
    required_inputs: tuple[str, ...]

    def matches(self, idea: str) -> bool:
        lowered = idea.casefold()
        return sum(keyword.casefold() in lowered for keyword in self.keywords) >= 2

    def work_packages(self, project_id: str) -> list[WorkPackage]:
        return [
            WorkPackage(
                project_id=project_id,
                title="WP1 Literature evidence",
                objective="Build a locatable evidence map for metallic ductile-damage mechanisms.",
                tasks=[
                    (
                        "Search dislocation, void nucleation/growth, stress triaxiality, "
                        "and MD studies"
                    ),
                    "Separate material, potential, temperature, strain-rate, and size effects",
                    "Create reading cards and nearest-work comparison",
                ],
                expected_artifacts=["search ledger", "reading cards", "claim-evidence map"],
                acceptance_checks=[
                    "no invented records",
                    "mechanism claims retain paper locators",
                    "conflicting mechanisms remain visible",
                ],
            ),
            WorkPackage(
                project_id=project_id,
                title="WP2 MD protocol",
                objective="Register a reproducible atomistic loading and observation protocol.",
                tasks=[
                    (
                        "Lock material, crystal/orientation, geometry, boundary conditions, "
                        "and potential"
                    ),
                    (
                        "Lock minimization/equilibration/loading, thermostat, timestep, "
                        "and dump cadence"
                    ),
                    "Register stress, strain, dislocation, void, and lattice-disorder observables",
                ],
                expected_artifacts=["protocol", "environment manifest", "input checksum"],
                acceptance_checks=[
                    "all physical parameters carry units",
                    "potential and input data are versioned",
                    "no unbounded parameter search",
                ],
                dependencies=["WP1 Literature evidence"],
            ),
            WorkPackage(
                project_id=project_id,
                title="WP3 Damage analysis",
                objective="Post-process registered trajectory-derived observations with lineage.",
                tasks=[
                    "Validate monotonic strain and finite observables",
                    "Measure elastic slope, peak stress, damage onset, and stress-loss strain",
                    "Relate changes in dislocation density, void fraction, and lattice disorder",
                ],
                expected_artifacts=["run manifest", "result JSON", "artifact checksums"],
                acceptance_checks=[
                    "input/output checksums are recorded",
                    "synthetic fixtures stay labelled",
                    "mechanism indicators are not promoted to causal proof",
                ],
                dependencies=["WP2 MD protocol"],
            ),
            WorkPackage(
                project_id=project_id,
                title="WP4 Manuscript",
                objective="Draft only evidence-supported mechanism statements and visible gaps.",
                tasks=["Outline", "Draft", "Result lineage audit", "Reviewer-directed revision"],
                expected_artifacts=["manuscript draft", "review report"],
                acceptance_checks=[
                    "all numeric results cite execution evidence",
                    "synthetic results cannot close the manuscript gate",
                    "alternative mechanisms and limitations remain explicit",
                ],
                dependencies=["WP1 Literature evidence", "WP3 Damage analysis"],
            ),
        ]


METAL_DUCTILE_DAMAGE = ResearchDomainProfile(
    profile_id="metal_ductile_damage_v1",
    name="Molecular-dynamics metallic ductile-damage analysis",
    keywords=(
        "分子动力学",
        "金属",
        "韧性损伤",
        "molecular dynamics",
        "ductile damage",
        "dislocation",
        "void",
    ),
    research_questions=(
        "在给定晶体取向、温度、应变率与势函数下，屈服到失稳经历哪些可观测阶段？",
        "位错演化、空洞形核/长大与晶格无序分别在何种应变区间先于应力下降出现？",
        "材料尺寸、边界条件、缺陷和应力三轴度改变时，损伤起始与断裂指标是否保持一致？",
        "哪些观测只能说明相关性，哪些额外对照或消融能够反驳候选机理？",
    ),
    variables=(
        "material/crystal orientation",
        "interatomic potential version",
        "temperature K",
        "strain rate s^-1",
        "stress-strain response GPa",
        "dislocation density m^-2",
        "void fraction",
        "centrosymmetry/lattice disorder",
    ),
    falsification_tests=(
        "若损伤指标变化不领先于或不伴随持续应力下降，则该指标不能支持主导机理表述。",
        "若更换尺寸、取向或势函数后机制次序反转，则结论必须限定适用边界。",
        "若去除初始缺陷后候选机制仍无可重复差异，则缺陷驱动假设被削弱。",
    ),
    required_inputs=(
        "许可明确的相关论文或用户授权全文",
        "带 checksum 的 MD 输入/轨迹衍生观测",
        "材料、势函数、边界、温度、应变率、seed 和软件环境",
    ),
)


def select_domain_profile(idea: str) -> ResearchDomainProfile | None:
    return METAL_DUCTILE_DAMAGE if METAL_DUCTILE_DAMAGE.matches(idea) else None
