from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from autoresearch.config import Settings


class WritingSkillError(RuntimeError):
    pass


@dataclass(frozen=True)
class WritingSkillContext:
    name: str
    version: str
    source_repository: str
    source_commit: str
    source_path: str
    license: str
    mode: str
    skill_dir: Path
    prompt_text: str
    package_digest: str
    prompt_files: dict[str, str] = field(default_factory=dict)

    def safe_summary(self) -> dict[str, str]:
        return {
            "name": self.name,
            "version": self.version,
            "source_repository": self.source_repository,
            "source_commit": self.source_commit,
            "source_path": self.source_path,
            "license": self.license,
            "mode": self.mode,
            "package_digest": self.package_digest,
        }

    def select_prompt(self, *relative_paths: str) -> str:
        missing = [path for path in relative_paths if path not in self.prompt_files]
        if missing:
            raise WritingSkillError(
                "requested writing skill files were not loaded: " + ", ".join(missing)
            )
        return "".join(
            f"\n--- {path} ---\n{self.prompt_files[path]}" for path in relative_paths
        )


class NatureWritingSkillLoader:
    DEFAULT_MANIFEST = Path(__file__).parent / "resources" / "nature_article_writer.json"

    @staticmethod
    def _sha256(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @classmethod
    def _candidate_dirs(cls, settings: Settings) -> list[Path]:
        candidates: list[Path] = []
        if settings.nature_writing_skill_dir is not None:
            candidates.append(settings.nature_writing_skill_dir)
        candidates.extend(
            [
                Path.home() / ".codex" / "skills" / "nature-article-writer",
                Path.home() / ".agents" / "skills" / "nature-article-writer",
            ]
        )
        return list(dict.fromkeys(path.expanduser() for path in candidates))

    @classmethod
    def load(
        cls,
        settings: Settings,
        *,
        manifest_path: Path | None = None,
    ) -> WritingSkillContext | None:
        path = manifest_path or cls.DEFAULT_MANIFEST
        manifest = json.loads(path.read_text(encoding="utf-8"))
        skill_dir = next(
            (
                candidate.resolve()
                for candidate in cls._candidate_dirs(settings)
                if candidate.is_dir()
            ),
            None,
        )
        if skill_dir is None:
            return None

        chunks: list[str] = []
        prompt_files: dict[str, str] = {}
        digest_input = bytearray()
        for relative, expected in manifest["files"].items():
            source = (skill_dir / Path(relative)).resolve()
            if not source.is_relative_to(skill_dir) or not source.is_file():
                raise WritingSkillError(f"required writing skill file is missing: {relative}")
            data = source.read_bytes()
            actual = cls._sha256(data)
            if actual != expected:
                raise WritingSkillError(f"writing skill checksum mismatch: {relative}")
            digest_input.extend(relative.encode("utf-8"))
            digest_input.extend(b"\0")
            digest_input.extend(data)
            decoded = data.decode("utf-8")
            prompt_files[relative] = decoded
            chunks.append(f"\n--- {relative} ---\n{decoded}")

        return WritingSkillContext(
            name=manifest["name"],
            version=manifest["version"],
            source_repository=manifest["source_repository"],
            source_commit=manifest["source_commit"],
            source_path=manifest["source_path"],
            license=manifest["license"],
            mode=manifest["default_mode"],
            skill_dir=skill_dir,
            prompt_text="".join(chunks),
            package_digest=cls._sha256(bytes(digest_input)),
            prompt_files=prompt_files,
        )

    @classmethod
    def safe_status(cls, settings: Settings) -> dict[str, Any]:
        try:
            context = cls.load(settings)
        except WritingSkillError as exc:
            return {"available": False, "error": type(exc).__name__}
        if context is None:
            return {"available": False, "error": None}
        return {"available": True, **context.safe_summary()}


class ScientificProseSkillLoader:
    DEFAULT_SKILL_DIR = Path(__file__).parent / "resources" / "autoresearch_scientific_prose"

    @classmethod
    def load(cls, *, skill_dir: Path | None = None) -> WritingSkillContext:
        resolved = (skill_dir or cls.DEFAULT_SKILL_DIR).resolve()
        source = resolved / "SKILL.md"
        if not source.is_file():
            raise WritingSkillError("bundled scientific prose skill is missing")
        data = source.read_bytes()
        prompt_text = data.decode("utf-8")
        return WritingSkillContext(
            name="autoresearch-scientific-prose",
            version="1.0.0",
            source_repository="builtin://AutoResearch",
            source_commit="repository",
            source_path="src/autoresearch/resources/autoresearch_scientific_prose",
            license="Proprietary",
            mode="scientific-prose",
            skill_dir=resolved,
            prompt_text=prompt_text,
            package_digest=hashlib.sha256(data).hexdigest(),
            prompt_files={"SKILL.md": prompt_text},
        )

    @classmethod
    def safe_status(cls) -> dict[str, Any]:
        try:
            context = cls.load()
        except WritingSkillError as exc:
            return {"available": False, "error": type(exc).__name__}
        return {"available": True, **context.safe_summary()}
