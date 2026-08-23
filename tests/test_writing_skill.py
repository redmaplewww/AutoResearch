from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from autoresearch.config import Settings
from autoresearch.contracts import WritingWorkflowBundle
from autoresearch.writing_skill import (
    NatureWritingSkillLoader,
    ScientificProseSkillLoader,
    WritingSkillError,
)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(tmp_path: Path) -> tuple[Settings, Path, Path]:
    skill_dir = tmp_path / "nature-article-writer"
    skill_dir.mkdir()
    skill = b"# Nature writer\nFollow the complete editorial workflow.\n"
    modes = b"# Modes\nnature-article\n"
    (skill_dir / "SKILL.md").write_bytes(skill)
    references = skill_dir / "references"
    references.mkdir()
    (references / "modes.md").write_bytes(modes)
    manifest = {
        "name": "nature-article-writer",
        "version": "test",
        "source_repository": "https://example.invalid/skill",
        "source_commit": "abc123",
        "source_path": "nature-article-writer",
        "license": "NOASSERTION",
        "default_mode": "nature-article",
        "files": {
            "SKILL.md": _digest(skill),
            "references/modes.md": _digest(modes),
        },
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    settings = Settings(
        _env_file=None,
        LLM_PROVIDER="offline",
        AUTORESEARCH_NATURE_WRITING_SKILL_DIR=skill_dir,
    )
    return settings, manifest_path, skill_dir


def test_loader_builds_prompt_only_from_pinned_files(tmp_path: Path):
    settings, manifest_path, _ = _fixture(tmp_path)

    context = NatureWritingSkillLoader.load(settings, manifest_path=manifest_path)

    assert context is not None
    assert context.mode == "nature-article"
    assert "complete editorial workflow" in context.prompt_text
    assert "references/modes.md" in context.prompt_text
    assert "nature-article" in context.select_prompt("references/modes.md")
    assert context.safe_summary()["license"] == "NOASSERTION"
    assert "prompt_text" not in context.safe_summary()


def test_loader_fails_closed_when_a_pinned_file_changes(tmp_path: Path):
    settings, manifest_path, skill_dir = _fixture(tmp_path)
    (skill_dir / "SKILL.md").write_text("tampered", encoding="utf-8")

    with pytest.raises(WritingSkillError, match="checksum mismatch"):
        NatureWritingSkillLoader.load(settings, manifest_path=manifest_path)


def test_bundled_scientific_prose_skill_is_loadable_and_safe_to_report():
    context = ScientificProseSkillLoader.load()

    assert context.name == "autoresearch-scientific-prose"
    assert context.mode == "scientific-prose"
    assert "Separate architecture from prose" in context.prompt_text
    assert "prompt_text" not in context.safe_summary()
    assert ScientificProseSkillLoader.safe_status()["available"] is True


def test_workflow_bundle_normalizes_common_glm_json_shapes():
    bundle = WritingWorkflowBundle.model_validate(
        {
            "mode": "nature-article",
            "manuscriptBrief": {
                "audience": "Nature readers across atomistic simulation and fracture mechanics",
                "promise": "A source-bound and falsifiable molecular-dynamics comparison",
            },
            "editorialBlueprint": ["problem", "evidence", "implication"] * 4,
            "figureClaimMatrix": {"figure": "question and allowed claim"},
            "paragraphMap": ["paragraph job", "evidence source"] * 4,
            "title": "A source-bound molecular dynamics study",
            "sections": {
                "摘要": "A complete summary paragraph grounded in supplied sources.",
                "引言": "A complete introduction grounded in supplied sources.",
                "结果": "A result architecture grounded in the registered study design.",
                "讨论": "A bounded discussion of the proposed comparison.",
                "方法": "A reproducible method tied to the registered inputs.",
                "数据可用性": "Data follow the registered project records.",
                "代码可用性": "Code follows the registered repository record.",
                "参考文献": "Only supplied paper records are listed.",
                "Figure Legends": (
                    "Figure 1 | Study architecture. a, Question. b, Comparison. "
                    "c, Allowed interpretation grounded in supplied sources."
                ),
            },
            "issuesToConfirm": [{"issue": "material system"}],
        }
    )

    assert bundle.sections["Summary"].startswith("A complete")
    assert "audience" in bundle.manuscript_brief
    assert "material system" in bundle.issues_to_confirm[0]
