from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from autoresearch.contracts import (
    DocumentBlock,
    DocumentFormat,
    DocumentParseStatus,
    PaperRecord,
    ParsedDocument,
    ReaderDiagnostic,
    ReaderDiagnosticCode,
    ReadingSourceScope,
    SourceLocator,
    stable_id,
)
from autoresearch.storage import RecordStore

PARSER_NAME = "autoresearch.reader_parser"
PARSER_VERSION = "2"
MAX_DOCUMENT_BYTES = 25 * 1024 * 1024
MAX_BLOCK_CHARACTERS = 8_000
MAX_PDF_PAGES = 1_000
MAX_EXTRACTED_CHARACTERS = 5_000_000


@dataclass(frozen=True)
class ParseResult:
    document: ParsedDocument
    blocks: list[DocumentBlock]
    diagnostics: list[ReaderDiagnostic]

    @property
    def usable(self) -> bool:
        return bool(self.blocks) and self.document.source_scope in {
            ReadingSourceScope.FULL_TEXT,
            ReadingSourceScope.ABSTRACT,
        }


class PaperDocumentParser:
    """Deterministically parse supplied paper files into content-addressed blocks."""

    def __init__(self, store: RecordStore):
        self.store = store

    @staticmethod
    def checksum(data: bytes) -> str:
        return "sha256:" + sha256(data).hexdigest()

    @staticmethod
    def _section_label(text: str) -> str | None:
        heading = re.compile(
            r"^(?:"
            r"(?:\d+(?:\.\d+)*[.)]?\s+[^.!?。！？]{2,100})"
            r"|abstract|introduction|background|related work|methods?|methodology"
            r"|materials and methods|experiments?|results?|discussion|conclusions?"
            r"|limitations?|references|摘要|引言|背景|相关工作|方法|实验|结果"
            r"|讨论|结论|局限|参考文献"
            r")$",
            flags=re.IGNORECASE,
        )
        for line in text[:1000].splitlines()[:12]:
            candidate = re.sub(r"\s+", " ", line).strip()
            if candidate and heading.fullmatch(candidate):
                return candidate[:500]
        return None

    @staticmethod
    def _section_at(text: str, offset: int) -> str | None:
        heading = re.compile(
            r"^(?:"
            r"(?:\d+(?:\.\d+)*[.)]?\s+[^.!?。！？]{2,100})"
            r"|abstract|introduction|background|related work|methods?|methodology"
            r"|materials and methods|experiments?|results?|discussion|conclusions?"
            r"|limitations?|references|摘要|引言|背景|相关工作|方法|实验|结果"
            r"|讨论|结论|局限|参考文献"
            r")$",
            flags=re.IGNORECASE,
        )
        current: str | None = None
        for line in text[:offset].splitlines():
            candidate = re.sub(r"\s+", " ", line).strip()
            if candidate and heading.fullmatch(candidate):
                current = candidate[:500]
        return current

    @staticmethod
    def _reference_label(text: str, kind: str) -> str | None:
        labels = {
            "figure": r"(?:\bfig(?:ure)?\.?\s*\d+[a-z]?\b|图\s*\d+[a-z]?)",
            "table": r"(?:\btable\s*\d+[a-z]?\b|表\s*\d+[a-z]?)",
        }
        label = labels[kind]
        prefix = (
            rf"(?i)(?:results?|values?|scores?|findings?|shown|reported|presented|listed|"
            rf"see|according\s+to)(?:\s+\w+){{0,4}}\s+(?P<label>{label})"
        )
        suffix = (
            rf"(?i)(?P<label>{label})(?:\s+\w+){{0,3}}\s+"
            rf"(?:shows?|reports?|presents?|lists?|summarizes?|compares?)"
        )
        chinese = (
            rf"(?i)(?:结果|数值|得分|参见)[^。！？]{{0,40}}(?P<label>{label})"
            rf"|(?P<label_suffix>{label})[^。！？]{{0,20}}(?:显示|表明|报告|列出|汇总|比较)"
        )
        match = re.search(prefix, text) or re.search(suffix, text) or re.search(chinese, text)
        if match is None:
            return None
        value = match.groupdict().get("label") or match.groupdict().get("label_suffix")
        return re.sub(r"\s+", " ", value).strip()[:100]

    def _locator_section(
        self,
        document: ParsedDocument,
        block: DocumentBlock,
        end_offset: int,
    ) -> str | None:
        local = self._section_at(block.text, end_offset)
        if local is not None:
            return local
        for block_id in reversed(document.block_ids[: block.ordinal]):
            previous = self.get_block(block_id)
            if previous is None:
                raise ValueError(f"parsed document block is missing: {block_id}")
            if previous.document_id != document.document_id:
                raise ValueError("previous locator block provenance mismatch")
            inherited = self._section_at(previous.text, len(previous.text))
            if inherited is not None:
                return inherited
        return None

    @staticmethod
    def _document_id(
        paper: PaperRecord,
        checksum: str,
        format: DocumentFormat,
        source_scope: ReadingSourceScope,
        status: DocumentParseStatus,
        source_uri: str | None,
        diagnostics: list[ReaderDiagnostic],
    ) -> str:
        diagnostic_fingerprint = "|".join(
            sorted(
                f"{item.code.value}:{item.stage}:"
                f"{item.source_uri or ''}:{item.source_checksum or ''}:"
                f"{','.join(str(page) for page in item.affected_pages)}"
                for item in diagnostics
            )
        )
        return stable_id(
            "document",
            paper.project_id,
            paper.paper_id,
            checksum,
            format.value,
            source_scope.value,
            status.value,
            source_uri or "",
            diagnostic_fingerprint,
            PARSER_NAME,
            PARSER_VERSION,
        )

    @staticmethod
    def _chunks(text: str) -> list[str]:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not normalized:
            return []
        paragraphs = [item.strip() for item in re.split(r"\n\s*\n+", normalized) if item.strip()]
        chunks: list[str] = []
        current = ""
        for paragraph in paragraphs:
            remaining = paragraph
            while len(remaining) > MAX_BLOCK_CHARACTERS:
                if current:
                    chunks.append(current)
                    current = ""
                split_at = remaining.rfind(" ", 0, MAX_BLOCK_CHARACTERS)
                if split_at < MAX_BLOCK_CHARACTERS // 2:
                    split_at = MAX_BLOCK_CHARACTERS
                chunks.append(remaining[:split_at].strip())
                remaining = remaining[split_at:].strip()
            candidate = remaining if not current else f"{current}\n\n{remaining}"
            if len(candidate) <= MAX_BLOCK_CHARACTERS:
                current = candidate
            else:
                chunks.append(current)
                current = remaining
        if current:
            chunks.append(current)
        return chunks

    @classmethod
    def _block(
        cls,
        *,
        paper: PaperRecord,
        document_id: str,
        ordinal: int,
        text: str,
        page_number: int | None,
    ) -> DocumentBlock:
        text_checksum = cls.checksum(text.encode("utf-8"))
        return DocumentBlock(
            block_id=stable_id(
                "block",
                document_id,
                ordinal,
                page_number or "text",
                text_checksum,
            ),
            project_id=paper.project_id,
            paper_id=paper.paper_id,
            document_id=document_id,
            ordinal=ordinal,
            text=text,
            text_checksum=text_checksum,
            page_number=page_number,
            section=cls._section_label(text),
        )

    @staticmethod
    def _diagnostic(
        paper: PaperRecord,
        *,
        document_id: str | None,
        code: ReaderDiagnosticCode,
        stage: str,
        message: str,
        retryable: bool = False,
        resolution: str = "",
        affected_pages: list[int] | None = None,
        source_uri: str | None = None,
        source_checksum: str | None = None,
    ) -> ReaderDiagnostic:
        pages = affected_pages or []
        return ReaderDiagnostic(
            diagnostic_id=stable_id(
                "reader_diag",
                paper.project_id,
                paper.paper_id,
                document_id or "none",
                code.value,
                stage,
                ",".join(str(page) for page in pages),
            ),
            project_id=paper.project_id,
            paper_id=paper.paper_id,
            document_id=document_id,
            source_uri=source_uri,
            source_checksum=source_checksum,
            code=code,
            stage=stage,
            message=message,
            retryable=retryable,
            resolution=resolution,
            affected_pages=pages,
        )

    def _load(self, document_id: str) -> ParseResult | None:
        raw_document = self.store.get("parsed_document", document_id)
        if raw_document is None:
            return None
        document = ParsedDocument.model_validate(raw_document)
        blocks = [
            DocumentBlock.model_validate(raw)
            for block_id in document.block_ids
            if (raw := self.store.get("document_block", block_id)) is not None
        ]
        diagnostics = [
            ReaderDiagnostic.model_validate(raw)
            for diagnostic_id in document.diagnostic_ids
            if (raw := self.store.get("reader_diagnostic", diagnostic_id)) is not None
        ]
        if (
            len(blocks) != len(document.block_ids)
            or len(diagnostics) != len(document.diagnostic_ids)
        ):
            return None
        for ordinal, (block_id, block) in enumerate(zip(document.block_ids, blocks, strict=True)):
            checksum = self.checksum(block.text.encode("utf-8"))
            expected_id = stable_id(
                "block",
                document.document_id,
                ordinal,
                block.page_number or "text",
                checksum,
            )
            if (
                block.block_id != block_id
                or block.block_id != expected_id
                or block.project_id != document.project_id
                or block.paper_id != document.paper_id
                or block.document_id != document.document_id
                or block.ordinal != ordinal
                or block.text_checksum != checksum
            ):
                return None
        return ParseResult(document=document, blocks=blocks, diagnostics=diagnostics)

    def _persist(
        self,
        document: ParsedDocument,
        blocks: list[DocumentBlock],
        diagnostics: list[ReaderDiagnostic],
    ) -> ParseResult:
        for block in blocks:
            self.store.put(
                "document_block",
                block.block_id,
                block,
                project_id=block.project_id,
                partition="papers",
            )
        for diagnostic in diagnostics:
            self.store.put(
                "reader_diagnostic",
                diagnostic.diagnostic_id,
                diagnostic,
                project_id=diagnostic.project_id,
                partition="papers",
            )
        self.store.put(
            "parsed_document",
            document.document_id,
            document,
            project_id=document.project_id,
            partition="papers",
        )
        return ParseResult(document=document, blocks=blocks, diagnostics=diagnostics)

    def _result(
        self,
        paper: PaperRecord,
        *,
        format: DocumentFormat,
        checksum: str,
        status: DocumentParseStatus,
        source_scope: ReadingSourceScope,
        source_uri: str | None,
        block_values: list[tuple[str, int | None]],
        diagnostics: list[ReaderDiagnostic],
        page_count: int | None = None,
    ) -> ParseResult:
        document_id = self._document_id(
            paper,
            checksum,
            format,
            source_scope,
            status,
            source_uri,
            diagnostics,
        )
        cached = self._load(document_id)
        if cached is not None and (
            cached.document.document_id == document_id
            and cached.document.project_id == paper.project_id
            and cached.document.paper_id == paper.paper_id
            and cached.document.format == format
            and cached.document.checksum == checksum
            and cached.document.status == status
            and cached.document.source_scope == source_scope
            and cached.document.source_uri == source_uri
            and cached.document.parser_name == PARSER_NAME
            and cached.document.parser_version == PARSER_VERSION
            and cached.document.page_count == page_count
        ):
            return cached
        rebound_diagnostics = [
            diagnostic.model_copy(update={"document_id": document_id})
            for diagnostic in diagnostics
        ]
        rebound_diagnostics = [
            diagnostic.model_copy(
                update={
                    "diagnostic_id": stable_id(
                        "reader_diag",
                        paper.project_id,
                        paper.paper_id,
                        document_id,
                        diagnostic.code.value,
                        diagnostic.stage,
                        ",".join(str(page) for page in diagnostic.affected_pages),
                    )
                }
            )
            for diagnostic in rebound_diagnostics
        ]
        blocks = [
            self._block(
                paper=paper,
                document_id=document_id,
                ordinal=ordinal,
                text=text,
                page_number=page_number,
            )
            for ordinal, (text, page_number) in enumerate(block_values)
        ]
        document = ParsedDocument(
            document_id=document_id,
            project_id=paper.project_id,
            paper_id=paper.paper_id,
            format=format,
            checksum=checksum,
            status=status,
            source_scope=source_scope,
            source_uri=source_uri,
            parser_name=PARSER_NAME,
            parser_version=PARSER_VERSION,
            block_ids=[block.block_id for block in blocks],
            page_count=page_count,
            character_count=sum(len(block.text) for block in blocks),
            diagnostic_ids=[item.diagnostic_id for item in rebound_diagnostics],
        )
        return self._persist(document, blocks, rebound_diagnostics)

    def _fallback(
        self,
        paper: PaperRecord,
        diagnostics: list[ReaderDiagnostic],
    ) -> ParseResult:
        if paper.abstract.strip():
            text = paper.abstract.strip()
            return self._result(
                paper,
                format=DocumentFormat.ABSTRACT,
                checksum=self.checksum(text.encode("utf-8")),
                status=DocumentParseStatus.METADATA_ONLY,
                source_scope=ReadingSourceScope.ABSTRACT,
                source_uri=paper.url,
                block_values=[(text, None)],
                diagnostics=diagnostics,
            )
        diagnostic = self._diagnostic(
            paper,
            document_id=None,
            code=ReaderDiagnosticCode.INSUFFICIENT_EVIDENCE,
            stage="source_selection",
            message="No full text or abstract was available for evidence-backed reading.",
            resolution="Supply an authorized full-text file or a source abstract.",
        )
        all_diagnostics = [*diagnostics, diagnostic]
        checksum = self.checksum(paper.title.encode("utf-8"))
        return self._result(
            paper,
            format=DocumentFormat.METADATA,
            checksum=checksum,
            status=DocumentParseStatus.METADATA_ONLY,
            source_scope=ReadingSourceScope.METADATA,
            source_uri=paper.url,
            block_values=[],
            diagnostics=all_diagnostics,
        )

    def parse(self, paper: PaperRecord) -> ParseResult:
        if not paper.full_text_path:
            return self._fallback(paper, [])

        path = Path(paper.full_text_path)
        if not path.is_file():
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.FULL_TEXT_MISSING,
                stage="source_open",
                message="The supplied full-text file does not exist.",
                resolution="Supply an existing authorized local file.",
                source_uri=str(path),
            )
            if paper.abstract.strip():
                return self._fallback(paper, [diagnostic])
            reference_checksum = self.checksum(str(path).encode("utf-8"))
            return self._result(
                paper,
                format=DocumentFormat.METADATA,
                checksum=reference_checksum,
                status=DocumentParseStatus.MISSING,
                source_scope=ReadingSourceScope.METADATA,
                source_uri=str(path),
                block_values=[],
                diagnostics=[diagnostic],
            )

        try:
            file_size = path.stat().st_size
        except OSError:
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.FULL_TEXT_MISSING,
                stage="source_open",
                message="The supplied full-text file could not be read.",
                retryable=True,
                resolution="Check the file permissions and retry.",
                source_uri=str(path),
            )
            return self._fallback(paper, [diagnostic])

        if file_size > MAX_DOCUMENT_BYTES:
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.DOCUMENT_TOO_LARGE,
                stage="source_validation",
                message="The supplied document exceeds the local parser size limit.",
                resolution=f"Supply a document no larger than {MAX_DOCUMENT_BYTES} bytes.",
                source_uri=str(path),
            )
            if paper.abstract.strip():
                return self._fallback(paper, [diagnostic])
            reference_checksum = self.checksum(f"{path}:{file_size}".encode())
            return self._result(
                paper,
                format=DocumentFormat.METADATA,
                checksum=reference_checksum,
                status=DocumentParseStatus.UNSUPPORTED,
                source_scope=ReadingSourceScope.METADATA,
                source_uri=str(path),
                block_values=[],
                diagnostics=[diagnostic],
            )

        try:
            data = path.read_bytes()
        except OSError:
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.FULL_TEXT_MISSING,
                stage="source_open",
                message="The supplied full-text file could not be read.",
                retryable=True,
                resolution="Check the file permissions and retry.",
                source_uri=str(path),
            )
            return self._fallback(paper, [diagnostic])

        checksum = self.checksum(data)
        if len(data) > MAX_DOCUMENT_BYTES:
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.DOCUMENT_TOO_LARGE,
                stage="source_validation",
                message="The supplied document exceeds the local parser size limit.",
                resolution=f"Supply a document no larger than {MAX_DOCUMENT_BYTES} bytes.",
                source_uri=str(path),
                source_checksum=checksum,
            )
            if paper.abstract.strip():
                return self._fallback(paper, [diagnostic])
            return self._result(
                paper,
                format=DocumentFormat.METADATA,
                checksum=checksum,
                status=DocumentParseStatus.UNSUPPORTED,
                source_scope=ReadingSourceScope.METADATA,
                source_uri=str(path),
                block_values=[],
                diagnostics=[diagnostic],
            )

        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return self._parse_pdf(paper, path, data, checksum)
        if suffix in {".txt", ".md"}:
            return self._parse_text(paper, path, data, checksum)

        diagnostic = self._diagnostic(
            paper,
            document_id=None,
            code=ReaderDiagnosticCode.UNSUPPORTED_MEDIA,
            stage="source_validation",
            message="The supplied document format is not supported by this reader profile.",
            resolution="Supply a born-digital PDF, UTF-8 text, or Markdown file.",
            source_uri=str(path),
            source_checksum=checksum,
        )
        if paper.abstract.strip():
            return self._fallback(paper, [diagnostic])
        return self._result(
            paper,
            format=DocumentFormat.METADATA,
            checksum=checksum,
            status=DocumentParseStatus.UNSUPPORTED,
            source_scope=ReadingSourceScope.METADATA,
            source_uri=str(path),
            block_values=[],
            diagnostics=[diagnostic],
        )

    def _parse_text(
        self,
        paper: PaperRecord,
        path: Path,
        data: bytes,
        checksum: str,
    ) -> ParseResult:
        diagnostics: list[ReaderDiagnostic] = []
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
            diagnostics.append(
                self._diagnostic(
                    paper,
                    document_id=None,
                    code=ReaderDiagnosticCode.TEXT_DECODE_REPLACED,
                    stage="text_decode",
                    message="Invalid UTF-8 bytes were replaced during text decoding.",
                    resolution="Resave the source as valid UTF-8 for lossless parsing.",
                    source_uri=str(path),
                    source_checksum=checksum,
                )
            )
        if len(text) > MAX_EXTRACTED_CHARACTERS:
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.DOCUMENT_TOO_LARGE,
                stage="text_parse",
                message="The decoded text exceeds the local extraction character limit.",
                resolution=(
                    f"Supply text no longer than {MAX_EXTRACTED_CHARACTERS} characters."
                ),
                source_uri=str(path),
                source_checksum=checksum,
            )
            if paper.abstract.strip():
                return self._fallback(paper, [*diagnostics, diagnostic])
            return self._result(
                paper,
                format=DocumentFormat.TEXT,
                checksum=checksum,
                status=DocumentParseStatus.UNSUPPORTED,
                source_scope=ReadingSourceScope.METADATA,
                source_uri=str(path),
                block_values=[],
                diagnostics=[*diagnostics, diagnostic],
            )
        chunks = self._chunks(text)
        if not chunks:
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.EMPTY_TEXT,
                stage="text_parse",
                message="The supplied text document contains no extractable text.",
                resolution="Supply a non-empty UTF-8 text document.",
                source_uri=str(path),
                source_checksum=checksum,
            )
            if paper.abstract.strip():
                return self._fallback(paper, [*diagnostics, diagnostic])
            return self._result(
                paper,
                format=DocumentFormat.TEXT,
                checksum=checksum,
                status=DocumentParseStatus.EMPTY,
                source_scope=ReadingSourceScope.METADATA,
                source_uri=str(path),
                block_values=[],
                diagnostics=[*diagnostics, diagnostic],
            )
        status = DocumentParseStatus.PARTIAL if diagnostics else DocumentParseStatus.PARSED
        return self._result(
            paper,
            format=DocumentFormat.TEXT,
            checksum=checksum,
            status=status,
            source_scope=ReadingSourceScope.FULL_TEXT,
            source_uri=str(path),
            block_values=[(chunk, None) for chunk in chunks],
            diagnostics=diagnostics,
        )

    def _parse_pdf(
        self,
        paper: PaperRecord,
        path: Path,
        data: bytes,
        checksum: str,
    ) -> ParseResult:
        diagnostics: list[ReaderDiagnostic] = []
        pdf_opening = True
        try:
            reader = PdfReader(BytesIO(data))
            encrypted = reader.is_encrypted and reader.decrypt("") == 0
            page_count = 0 if encrypted else len(reader.pages)
            pdf_opening = False
            if encrypted:
                diagnostic = self._diagnostic(
                    paper,
                    document_id=None,
                    code=ReaderDiagnosticCode.ENCRYPTED_PDF,
                    stage="pdf_open",
                    message="The supplied PDF is encrypted and cannot be read without a password.",
                    resolution="Supply an authorized decrypted copy.",
                    source_uri=str(path),
                    source_checksum=checksum,
                )
                if paper.abstract.strip():
                    return self._fallback(paper, [diagnostic])
                return self._result(
                    paper,
                    format=DocumentFormat.PDF,
                    checksum=checksum,
                    status=DocumentParseStatus.ENCRYPTED,
                    source_scope=ReadingSourceScope.METADATA,
                    source_uri=str(path),
                    block_values=[],
                    diagnostics=[diagnostic],
                )
            if page_count > MAX_PDF_PAGES:
                diagnostic = self._diagnostic(
                    paper,
                    document_id=None,
                    code=ReaderDiagnosticCode.DOCUMENT_TOO_LARGE,
                    stage="pdf_parse",
                    message="The PDF exceeds the local page-count limit.",
                    resolution=f"Supply a PDF with no more than {MAX_PDF_PAGES} pages.",
                    source_uri=str(path),
                    source_checksum=checksum,
                )
                if paper.abstract.strip():
                    return self._fallback(paper, [diagnostic])
                return self._result(
                    paper,
                    format=DocumentFormat.PDF,
                    checksum=checksum,
                    status=DocumentParseStatus.UNSUPPORTED,
                    source_scope=ReadingSourceScope.METADATA,
                    source_uri=str(path),
                    block_values=[],
                    diagnostics=[diagnostic],
                    page_count=page_count,
                )
            if page_count == 0:
                diagnostic = self._diagnostic(
                    paper,
                    document_id=None,
                    code=ReaderDiagnosticCode.EMPTY_TEXT,
                    stage="pdf_parse",
                    message="The supplied PDF has no pages.",
                    resolution="Supply a non-empty born-digital PDF.",
                    source_uri=str(path),
                    source_checksum=checksum,
                )
                if paper.abstract.strip():
                    return self._fallback(paper, [diagnostic])
                return self._result(
                    paper,
                    format=DocumentFormat.PDF,
                    checksum=checksum,
                    status=DocumentParseStatus.EMPTY,
                    source_scope=ReadingSourceScope.METADATA,
                    source_uri=str(path),
                    block_values=[],
                    diagnostics=[diagnostic],
                    page_count=0,
                )

            block_values: list[tuple[str, int | None]] = []
            failed_pages: list[int] = []
            empty_pages: list[int] = []
            extracted_characters = 0
            for page_number, page in enumerate(reader.pages, start=1):
                try:
                    page_text = (page.extract_text() or "").strip()
                except Exception:
                    failed_pages.append(page_number)
                    continue
                extracted_characters += len(page_text)
                if extracted_characters > MAX_EXTRACTED_CHARACTERS:
                    diagnostic = self._diagnostic(
                        paper,
                        document_id=None,
                        code=ReaderDiagnosticCode.DOCUMENT_TOO_LARGE,
                        stage="pdf_text_extract",
                        message="Extracted PDF text exceeds the local character limit.",
                        resolution=(
                            "Supply a smaller PDF or an approved pre-extracted text artifact."
                        ),
                        source_uri=str(path),
                        source_checksum=checksum,
                    )
                    if paper.abstract.strip():
                        return self._fallback(paper, [diagnostic])
                    return self._result(
                        paper,
                        format=DocumentFormat.PDF,
                        checksum=checksum,
                        status=DocumentParseStatus.UNSUPPORTED,
                        source_scope=ReadingSourceScope.METADATA,
                        source_uri=str(path),
                        block_values=[],
                        diagnostics=[diagnostic],
                        page_count=page_count,
                    )
                chunks = self._chunks(page_text)
                if not chunks:
                    empty_pages.append(page_number)
                    continue
                block_values.extend((chunk, page_number) for chunk in chunks)

            if not block_values:
                diagnostic = self._diagnostic(
                    paper,
                    document_id=None,
                    code=ReaderDiagnosticCode.OCR_REQUIRED,
                    stage="pdf_text_extract",
                    message="The PDF contains pages but no extractable text.",
                    resolution="Provide a born-digital PDF or run an approved OCR profile.",
                    affected_pages=list(range(1, page_count + 1)),
                    source_uri=str(path),
                    source_checksum=checksum,
                )
                if paper.abstract.strip():
                    return self._fallback(paper, [diagnostic])
                return self._result(
                    paper,
                    format=DocumentFormat.PDF,
                    checksum=checksum,
                    status=DocumentParseStatus.OCR_REQUIRED,
                    source_scope=ReadingSourceScope.METADATA,
                    source_uri=str(path),
                    block_values=[],
                    diagnostics=[diagnostic],
                    page_count=page_count,
                )

            affected = sorted({*failed_pages, *empty_pages})
            if affected:
                diagnostics.append(
                    self._diagnostic(
                        paper,
                        document_id=None,
                        code=ReaderDiagnosticCode.PARTIAL_PARSE,
                        stage="pdf_text_extract",
                        message="Some PDF pages produced no usable text.",
                        resolution="Review the affected pages or use an approved OCR profile.",
                        affected_pages=affected,
                        source_uri=str(path),
                        source_checksum=checksum,
                    )
                )
            status = DocumentParseStatus.PARTIAL if diagnostics else DocumentParseStatus.PARSED
            return self._result(
                paper,
                format=DocumentFormat.PDF,
                checksum=checksum,
                status=status,
                source_scope=ReadingSourceScope.FULL_TEXT,
                source_uri=str(path),
                block_values=block_values,
                diagnostics=diagnostics,
                page_count=page_count,
            )
        except Exception:
            if not pdf_opening:
                raise
            diagnostic = self._diagnostic(
                paper,
                document_id=None,
                code=ReaderDiagnosticCode.MALFORMED_DOCUMENT,
                stage="pdf_open",
                message="The supplied PDF is malformed or unreadable.",
                resolution="Supply a valid born-digital PDF.",
                source_uri=str(path),
                source_checksum=checksum,
            )
            if paper.abstract.strip():
                return self._fallback(paper, [diagnostic])
            return self._result(
                paper,
                format=DocumentFormat.PDF,
                checksum=checksum,
                status=DocumentParseStatus.MALFORMED,
                source_scope=ReadingSourceScope.METADATA,
                source_uri=str(path),
                block_values=[],
                diagnostics=[diagnostic],
            )

    def get_document(self, document_id: str) -> ParsedDocument | None:
        raw = self.store.get("parsed_document", document_id)
        return ParsedDocument.model_validate(raw) if raw is not None else None

    def get_block(self, block_id: str) -> DocumentBlock | None:
        raw = self.store.get("document_block", block_id)
        return DocumentBlock.model_validate(raw) if raw is not None else None

    def blocks_for(self, document: ParsedDocument) -> list[DocumentBlock]:
        blocks: list[DocumentBlock] = []
        for ordinal, block_id in enumerate(document.block_ids):
            block = self.get_block(block_id)
            if block is None:
                raise ValueError(f"parsed document block is missing: {block_id}")
            if (
                block.project_id != document.project_id
                or block.paper_id != document.paper_id
                or block.document_id != document.document_id
                or block.ordinal != ordinal
                or block.text_checksum != self.checksum(block.text.encode("utf-8"))
            ):
                raise ValueError(f"parsed document block provenance mismatch: {block_id}")
            blocks.append(block)
        return blocks

    def locator_for(
        self,
        document: ParsedDocument,
        block: DocumentBlock,
        quote: str,
        start_offset: int | None = None,
    ) -> SourceLocator:
        if block.document_id != document.document_id or block.paper_id != document.paper_id:
            raise ValueError("block does not belong to parsed document")
        if block.text_checksum != self.checksum(block.text.encode("utf-8")):
            raise ValueError("block text checksum mismatch")
        start = block.text.find(quote) if start_offset is None else start_offset
        if start < 0:
            raise ValueError("quoted evidence is not present in the document block")
        if block.text[start : start + len(quote)] != quote:
            raise ValueError("quoted evidence does not match the requested block offset")
        return SourceLocator(
            document_id=document.document_id,
            document_checksum=document.checksum,
            block_id=block.block_id,
            block_ordinal=block.ordinal,
            page_number=block.page_number,
            section=self._locator_section(
                document,
                block,
                start + len(quote),
            ),
            figure_label=self._reference_label(quote, "figure"),
            table_label=self._reference_label(quote, "table"),
            start_offset=start,
            end_offset=start + len(quote),
        )

    def validate_locator(
        self,
        document: ParsedDocument,
        locator: SourceLocator,
        quote: str,
    ) -> DocumentBlock:
        if locator.document_id != document.document_id:
            raise ValueError("locator document identity mismatch")
        if locator.document_checksum != document.checksum:
            raise ValueError("locator document checksum mismatch")
        block = self.get_block(locator.block_id)
        if block is None:
            raise ValueError("locator block does not exist")
        if block.text_checksum != self.checksum(block.text.encode("utf-8")):
            raise ValueError("locator block checksum mismatch")
        start = locator.start_offset
        end = locator.end_offset
        if start is None or end is None:
            raise ValueError("locator quote offsets are missing")
        if (
            block.project_id != document.project_id
            or block.paper_id != document.paper_id
            or block.document_id != document.document_id
            or block.ordinal != locator.block_ordinal
            or block.page_number != locator.page_number
            or self._locator_section(document, block, end) != locator.section
            or self._reference_label(quote, "figure") != locator.figure_label
            or self._reference_label(quote, "table") != locator.table_label
        ):
            raise ValueError("locator block provenance mismatch")
        if block.text[start:end] != quote:
            raise ValueError("locator quote offsets do not match source text")
        return block


def legacy_locator(locator: SourceLocator, scope: ReadingSourceScope) -> str:
    if scope == ReadingSourceScope.ABSTRACT:
        return "abstract"
    if locator.page_number is not None:
        base = f"p.{locator.page_number}#{locator.block_id}"
    else:
        base = f"block:{locator.block_id}"
    details = [
        value
        for value in (locator.section, locator.figure_label, locator.table_label)
        if value
    ]
    return base if not details else f"{base} ({'; '.join(details)})"
