from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from autoresearch.application import AutoResearchApplication
from autoresearch.config import Settings
from autoresearch.contracts import ProjectCreate
from autoresearch.llm import LLMJsonResult
from autoresearch.writing_skill import WritingSkillContext


class OfflineTestLLM:
    available = True
    settings = SimpleNamespace(llm_model="glm-offline-test")

    def __init__(self):
        self.calls: list[dict[str, str]] = []

    def complete_json_result(self, *, system: str, user: str) -> LLMJsonResult:
        self.calls.append({"system": system, "user": user})
        if "idea_decomposition" in system:
            payload = user
            data = {
                "idea_decomposition": ["problem", "evidence", "test"],
                "search_queries": [payload],
                "research_questions": ["What can be tested?"],
                "variables": ["registered variable"],
                "falsification_tests": ["Reject when the registered test fails."],
                "literature_questions": ["What is the strongest prior method?"],
                "innovation_axes": ["measurement", "boundary condition"],
            }
        elif "candidates array" in system:
            payload = json.loads(user)
            data = {
                "candidates": [
                    {
                        "statement": "Test the registered idea against the supplied papers.",
                        "rationale": "The supplied reading cards identify a comparison boundary.",
                        "differentiators": ["registered comparison", "falsifiable boundary"],
                        "falsification_test": "Reject if the registered comparison does not hold.",
                    }
                ]
            }
        elif "one figure_legends string" in system:
            data = {
                "figure_legends": (
                    "Figure 1 | Registered study architecture. a, Source-bound question. "
                    "b, Planned comparison. c, Allowed interpretation without observations."
                )
            }
        elif "Return JSON with a sections object only" in system:
            payload = json.loads(user)
            data = {"sections": payload["sections"]}
        elif "separate whole-document prose pass" in system:
            payload = json.loads(user)
            data = {"title": payload["title"], "sections": payload["sections"]}
        else:
            payload = json.loads(user)
            source_bundle = payload.get("source_bundle", payload)
            results = source_bundle.get("registered_results", [])
            result_text = (
                "\n".join(item["claim"] for item in results)
                if results
                else (
                    "The registered study design defines the analyses that will answer the "
                    "question."
                )
            )
            data = {
                "mode": "nature-article",
                "manuscript_brief": (
                    "Target: Nature Article. The paper tests one registered research question "
                    "using the supplied literature and result lineage."
                ),
                "editorial_blueprint": (
                    "Promise: connect the registered question to the supplied evidence. "
                    "The story moves from prior work to the decisive analysis and its boundary."
                ),
                "figure_claim_matrix": (
                    "Figure | Question | Observation | Allowed claim\n"
                    "Figure A | Registered question | Source-bound result | Bounded claim"
                ),
                "paragraph_map": (
                    "Section | Job | Evidence\nIntroduction | Define the gap | Reading cards\n"
                    "Results | Answer the question | Registered results"
                ),
                "title": "A source-bound test of the registered research question",
                "sections": {
                    "Summary": "The study links a defined question to registered evidence.",
                    "Introduction": (
                        "The supplied literature defines the comparison addressed here."
                    ),
                    "Results": result_text,
                    "Discussion": "The interpretation is limited to the registered comparison.",
                    "Methods": (
                        "The analysis follows the registered inputs and evaluation contract."
                    ),
                    "Data Availability": "Data availability follows the registered source records.",
                    "Code Availability": "Code availability follows the project repository record.",
                    "References": "Supplied paper records are retained with their identifiers.",
                    "Figure Legends": (
                        "Figure 1 | Registered study architecture. a, Source-bound question. "
                        "b, Planned comparison and allowed interpretation."
                    ),
                },
                "issues_to_confirm": [],
            }
        return LLMJsonResult(
            data=data,
            model="glm-offline-test",
            provider="offline-test-double",
            receipts=[{"id": "offline-test", "usage": {}}],
        )

    def complete_json(self, *, system: str, user: str):
        return self.complete_json_result(system=system, user=user).data


@pytest.fixture
def runtime(tmp_path: Path):
    repository_root = Path(__file__).resolve().parents[1]
    settings = Settings(
        _env_file=None,
        LLM_PROVIDER="offline",
        AUTORESEARCH_DATA_DIR=tmp_path / "var",
        AUTORESEARCH_DB_PATH=tmp_path / "var" / "autoresearch.sqlite3",
        AUTORESEARCH_CHECKPOINT_PATH=tmp_path / "var" / "checkpoints.sqlite3",
        AUTORESEARCH_PROJECTS_DIR=tmp_path / "paper-projects",
        AUTORESEARCH_TEMPLATE_DIR=repository_root / "paper-projects" / "_template",
        AUTORESEARCH_NETWORK_ENABLED=False,
    )
    application = AutoResearchApplication(settings)
    test_llm = OfflineTestLLM()
    test_skill = WritingSkillContext(
        name="nature-article-writer",
        version="test",
        source_repository="test://nature-skill",
        source_commit="test",
        source_path="nature-article-writer",
        license="test-only",
        mode="nature-article",
        skill_dir=tmp_path,
        prompt_text="Test-only Nature writing contract.",
        package_digest="test",
        prompt_files={
            "references/modes.md": "Test Nature mode contract.",
            "references/editorial-architecture.md": "Test editorial architecture contract.",
            "references/integrity-and-compliance.md": "Test integrity contract.",
        },
    )
    application.llm = test_llm
    application.orchestrator_agent.llm = test_llm
    application.reader.llm = test_llm
    application.writing.llm = test_llm
    application.writing.nature_skill = test_skill
    application.nature_writing_skill = test_skill
    yield application
    application.close()


@pytest.fixture
def project(runtime: AutoResearchApplication):
    runtime.create_project(
        ProjectCreate(
            project_id="demo",
            title="Demo evidence-governed research",
            idea="Evaluate evidence gates for research agents.",
        )
    )
    return runtime.projects.get("demo")
