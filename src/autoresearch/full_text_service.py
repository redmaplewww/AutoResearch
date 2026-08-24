from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from pypdf import PdfReader

from autoresearch.contracts import OpenAccessRecord, OpenAccessStatus, PaperRecord
from autoresearch.storage import RecordStore


@dataclass
class MaterializationResult:
    paper: PaperRecord
    diagnostics: list[str] = field(default_factory=list)


class FullTextMaterializer:
    """Materialize legal OA PDFs into the existing project literature tree."""

    def __init__(
        self,
        store: RecordStore,
        projects_dir: Path,
        *,
        timeout: float = 20.0,
        max_bytes: int = 25 * 1024 * 1024,
        client: httpx.Client | None = None,
    ):
        self.store = store
        self.projects_dir = Path(projects_dir).resolve()
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.client = client

    @staticmethod
    def _filename(paper: PaperRecord) -> str:
        identity = (paper.doi or paper.title).strip().lower()
        digest = hashlib.sha256(identity.encode()).hexdigest()[:24]
        return f"paper-{digest}.pdf"

    @staticmethod
    def _valid_pdf(path: Path) -> bool:
        try:
            return path.is_file() and path.stat().st_size > 0 and bool(PdfReader(path).pages)
        except Exception:
            return False

    def _target_path(self, paper: PaperRecord) -> Path:
        project_dir = (self.projects_dir / paper.project_id).resolve()
        if not project_dir.is_relative_to(self.projects_dir):
            raise ValueError("project path escaped projects directory")
        target_dir = project_dir / "02_literature" / "full_text"
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir / self._filename(paper)

    def _persist_path(self, paper: PaperRecord, target: Path) -> PaperRecord:
        updated = paper.model_copy(update={"full_text_path": str(target)})
        self.store.put(
            "paper",
            updated.paper_id,
            updated,
            project_id=updated.project_id,
            partition="papers",
        )
        return updated

    def materialize(
        self, paper: PaperRecord, oa_record: OpenAccessRecord
    ) -> MaterializationResult:
        diagnostics: list[str] = []
        if oa_record.status is not OpenAccessStatus.OPEN_ACCESS:
            return MaterializationResult(paper)
        url = (oa_record.fulltext_url or "").strip()
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"}:
            diagnostics.append(
                f"Full-text materialization skipped for {paper.paper_id}: URL is not HTTP(S)."
            )
            return MaterializationResult(paper, diagnostics)

        try:
            target = self._target_path(paper)
            if self._valid_pdf(target):
                return MaterializationResult(self._persist_path(paper, target))

            temporary_name: str | None = None
            try:
                stream = (
                    self.client.stream("GET", url)
                    if self.client is not None
                    else httpx.stream("GET", url, timeout=self.timeout, follow_redirects=True)
                )
                with stream as response:
                    response.raise_for_status()
                    content_length = response.headers.get("content-length")
                    if content_length and int(content_length) > self.max_bytes:
                        raise ValueError("response exceeds maximum download size")
                    with tempfile.NamedTemporaryFile(
                        mode="wb",
                        dir=target.parent,
                        prefix=f".{target.name}.",
                        suffix=".part",
                        delete=False,
                    ) as temporary:
                        temporary_name = temporary.name
                        total = 0
                        for chunk in response.iter_bytes(chunk_size=64 * 1024):
                            total += len(chunk)
                            if total > self.max_bytes:
                                raise ValueError("response exceeds maximum download size")
                            temporary.write(chunk)
                temporary_path = Path(temporary_name)
                content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                if content_type and content_type != "application/pdf":
                    raise ValueError(f"unsupported content type: {content_type}")
                if not self._valid_pdf(temporary_path):
                    raise ValueError("downloaded content is not a readable PDF")
                os.replace(temporary_path, target)
                temporary_name = None
            finally:
                if temporary_name:
                    Path(temporary_name).unlink(missing_ok=True)
            return MaterializationResult(self._persist_path(paper, target))
        except Exception as exc:
            reason = str(exc).strip() if isinstance(exc, ValueError) else ""
            detail = f": {reason[:160]}" if reason else ""
            diagnostics.append(
                f"Full-text materialization failed for {paper.paper_id}: "
                f"{type(exc).__name__}{detail}; paper retained."
            )
            return MaterializationResult(paper, diagnostics)
