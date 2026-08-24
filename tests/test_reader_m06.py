from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from autoresearch.application import AutoResearchApplication
from autoresearch.contracts import (
    DocumentParseStatus,
    EvidenceGrade,
    IdeaRelation,
    KnowledgePartition,
    PaperRecord,
    PaperVersionKind,
    ReaderDiagnostic,
    ReaderDiagnosticCode,
    ReadingAccessSnapshot,
    ReadingCard,
    ReadingReviewStatus,
    ReadingSourceScope,
    WikiPage,
    stable_id,
)
from autoresearch.reader_service import PaperReaderService


def _write_text_pdf(
    path: Path,
    pages: list[str | None],
    *,
    password: str | None = None,
) -> Path:
    writer = PdfWriter()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
        }
    )
    for text in pages:
        page = writer.add_blank_page(width=612, height=792)
        if text is None:
            continue
        page[NameObject("/Resources")] = DictionaryObject(
            {
                NameObject("/Font"): DictionaryObject(
                    {NameObject("/F1"): font}
                )
            }
        )
        content = DecodedStreamObject()
        commands = ["BT /F1 12 Tf 72 720 Td"]
        for index, line in enumerate(text.splitlines()):
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            if index:
                commands.append("0 -18 Td")
            commands.append(f"({escaped}) Tj")
        commands.append("ET")
        content.set_data(" ".join(commands).encode("ascii"))
        page[NameObject("/Contents")] = content
    if password is not None:
        writer.encrypt(password)
    with path.open("wb") as stream:
        writer.write(stream)
    return path


def _paper(path: Path | None, *, paper_id: str = "paper-reader") -> PaperRecord:
    return PaperRecord(
        paper_id=paper_id,
        project_id="demo",
        title="Traceable paper reading",
        abstract="",
        doi=f"10.1000/{paper_id}",
        url=f"https://example.invalid/{paper_id}",
        source="user_seed",
        source_record_id=paper_id,
        full_text_path=str(path) if path is not None else None,
    )


def _register(runtime: AutoResearchApplication, paper: PaperRecord) -> None:
    runtime.store.put(
        "paper",
        paper.paper_id,
        paper,
        project_id=paper.project_id,
        partition=KnowledgePartition.PAPERS.value,
    )
    runtime.knowledge.add_page(
        WikiPage(
            page_id=paper.paper_id,
            project_id=paper.project_id,
            partition=KnowledgePartition.PAPERS,
            title=paper.title,
            body=paper.abstract or paper.title,
            tags=["paper"],
        )
    )


def test_pdf_parser_keeps_exact_page_two_locator_and_repairs_tampered_cache(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    pdf_path = _write_text_pdf(
        tmp_path / "two-pages.pdf",
        [
            "We investigate traceable reading for research agents.",
            "Results show a 17 percent improvement on Benchmark Z and one limitation.",
        ],
    )
    paper = _paper(pdf_path)
    first = runtime.reader.parser.parse(paper)
    second = runtime.reader.parser.parse(paper)

    assert first.document.status == DocumentParseStatus.PARSED
    assert first.document.page_count == 2
    assert first.document.document_id == second.document.document_id
    assert [block.block_id for block in first.blocks] == [
        block.block_id for block in second.blocks
    ]
    page_two = next(block for block in first.blocks if block.page_number == 2)
    quote = "Results show a 17 percent improvement on Benchmark Z and one limitation."
    locator = runtime.reader.parser.locator_for(first.document, page_two, quote)
    validated = runtime.reader.parser.validate_locator(first.document, locator, quote)
    assert locator.page_number == 2
    assert validated.text[locator.start_offset : locator.end_offset] == quote

    raw_block = runtime.store.get("document_block", page_two.block_id)
    assert raw_block is not None
    raw_block["text"] = "tampered cache text"
    runtime.store.put(
        "document_block",
        page_two.block_id,
        raw_block,
        project_id="demo",
        partition="papers",
    )
    repaired = runtime.reader.parser.parse(paper)
    repaired_page_two = next(block for block in repaired.blocks if block.page_number == 2)
    assert repaired_page_two.text == quote
    runtime.reader.parser.validate_locator(repaired.document, locator, quote)


def test_parser_failure_profiles_and_abstract_fallback_keep_diagnostics(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    malformed = tmp_path / "malformed.pdf"
    malformed.write_bytes(b"not a pdf")
    blank = _write_text_pdf(tmp_path / "blank.pdf", [None])
    encrypted = _write_text_pdf(tmp_path / "encrypted.pdf", ["Secret text."], password="secret")
    empty_text = tmp_path / "empty.txt"
    empty_text.write_text("   ", encoding="utf-8")
    unsupported = tmp_path / "paper.docx"
    unsupported.write_bytes(b"not a supported document")
    missing = tmp_path / "missing.pdf"

    profiles = {
        malformed: (
            DocumentParseStatus.MALFORMED,
            ReaderDiagnosticCode.MALFORMED_DOCUMENT,
        ),
        blank: (DocumentParseStatus.OCR_REQUIRED, ReaderDiagnosticCode.OCR_REQUIRED),
        encrypted: (DocumentParseStatus.ENCRYPTED, ReaderDiagnosticCode.ENCRYPTED_PDF),
        empty_text: (DocumentParseStatus.EMPTY, ReaderDiagnosticCode.EMPTY_TEXT),
        unsupported: (
            DocumentParseStatus.UNSUPPORTED,
            ReaderDiagnosticCode.UNSUPPORTED_MEDIA,
        ),
        missing: (DocumentParseStatus.MISSING, ReaderDiagnosticCode.FULL_TEXT_MISSING),
    }
    for index, (path, (expected_status, expected_code)) in enumerate(profiles.items()):
        result = runtime.reader.parser.parse(_paper(path, paper_id=f"failure-{index}"))
        assert result.document.status == expected_status
        assert result.blocks == []
        assert result.diagnostics
        assert expected_code in {item.code for item in result.diagnostics}

    fallback_paper = _paper(missing, paper_id="abstract-fallback").model_copy(
        update={"abstract": "The abstract reports a bounded result from a controlled benchmark."}
    )
    fallback = runtime.reader.parser.parse(fallback_paper)
    assert fallback.document.source_scope == ReadingSourceScope.ABSTRACT
    diagnostic = next(
        item
        for item in fallback.diagnostics
        if item.code == ReaderDiagnosticCode.FULL_TEXT_MISSING
    )
    assert diagnostic.source_uri == str(missing)
    assert diagnostic.source_checksum is None

    _register(runtime, fallback_paper)
    fallback_outcome = runtime.reader.read(fallback_paper)
    fallback_card = ReadingCard.model_validate(
        runtime.store.get("reading_card", fallback_outcome.card_id)
    )
    assert fallback_card.source_scope == ReadingSourceScope.ABSTRACT
    fallback_evidence = [runtime.evidence.get(item) for item in fallback_card.evidence_ids]
    assert fallback_evidence
    assert all(item is not None and item.grade == EvidenceGrade.E1 for item in fallback_evidence)


def test_reader_builds_claim_evidence_chain_and_grounded_questions(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    pdf_path = _write_text_pdf(
        tmp_path / "reader.pdf",
        [
            (
                "We investigate traceable reading for research agents. "
                "The sample was selected using stratified random sampling."
            ),
            "Results show a 17 percent improvement on Benchmark Z and one limitation.",
        ],
    )
    paper = _paper(pdf_path, paper_id="service-paper")
    _register(runtime, paper)

    first = runtime.reader.read(paper)
    second = runtime.reader.read(paper)
    assert first == second
    assert first.succeeded is True
    card = ReadingCard.model_validate(runtime.store.get("reading_card", first.card_id))
    document = runtime.reader.parser.get_document(first.document_id)
    assert document is not None
    page_two_binding = next(
        binding
        for claim in card.claims
        if claim.kind == "finding"
        for binding in claim.bindings
        if binding.locator.page_number == 2
    )
    item = runtime.evidence.get(page_two_binding.evidence_id)
    assert item is not None
    assert item.grade == EvidenceGrade.E2
    assert item.source_id == paper.paper_id
    assert item.metadata["document_id"] == document.document_id
    assert item.metadata["block_id"] == page_two_binding.locator.block_id
    assert card.locators
    assert all(locator.startswith("p.2#") for locator in card.locators)
    citation_text = runtime.writing._citations([card])
    assert "p.2#" in citation_text
    assert "p.1#" not in citation_text
    assert item.source_locators == [page_two_binding.locator]
    block = runtime.reader.parser.validate_locator(
        document,
        page_two_binding.locator,
        page_two_binding.quote,
    )
    assert (
        block.text[
            page_two_binding.locator.start_offset : page_two_binding.locator.end_offset
        ]
        == page_two_binding.quote
    )

    answered = runtime.answer_paper(
        paper.paper_id,
        "What improvement appears on Benchmark Z?",
    )
    assert answered.unresolved is False
    assert answered.citations[0].locator.page_number == 2
    assert answered.evidence_ids

    unknown = runtime.answer_paper(paper.paper_id, "What zygomorphic quasar topology is used?")
    assert unknown.unresolved is True
    assert unknown.citations == []
    assert unknown.evidence_ids == []
    assert unknown.locators == []

    misleading_overlap = runtime.answer_paper(
        paper.paper_id,
        "What cancer treatment method does the paper report?",
    )
    assert misleading_overlap.unresolved is True
    assert misleading_overlap.evidence_ids == []

    missing_detail = runtime.answer_paper(paper.paper_id, "What was the sample size?")
    assert missing_detail.unresolved is True
    assert missing_detail.evidence_ids == []

    contextual_near_miss = runtime.answer_paper(
        paper.paper_id,
        "What is the sample size using stratified sampling?",
    )
    assert contextual_near_miss.unresolved is True
    assert contextual_near_miss.evidence_ids == []

    runtime.evidence.invalidate(answered.evidence_ids[0], "superseded", actor="reviewer")
    invalidated_answer = runtime.answer_paper(
        paper.paper_id,
        "What improvement appears on Benchmark Z?",
    )
    assert invalidated_answer.answer_id != answered.answer_id
    assert invalidated_answer.unresolved is True
    assert invalidated_answer.evidence_ids == []

    runtime.evidence.invalidate(card.evidence_ids[0], "bad extraction", actor="reviewer")
    invalidated_read = runtime.reader.read(paper)
    assert invalidated_read.succeeded is False
    assert invalidated_read.card_id is None
    diagnostic_codes = {
        ReaderDiagnostic.model_validate(runtime.store.get("reader_diagnostic", item_id)).code
        for item_id in invalidated_read.diagnostic_ids
    }
    assert ReaderDiagnosticCode.INVALIDATED_EVIDENCE in diagnostic_codes
    completion_events = [
        event
        for event in runtime.store.events("demo")
        if event["event_type"] == "reader.paper_completed"
    ]
    assert len(completion_events) == 1


def test_question_ranking_preserves_single_character_benchmark_identity(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "benchmark-identifiers.txt"
    source.write_text(
        "Results show a 5 percent improvement on Benchmark A. "
        "Results show a 17 percent improvement on Benchmark Z.",
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="benchmark-identifiers")
    _register(runtime, paper)
    runtime.reader.read(paper)

    answer = runtime.answer_paper(paper.paper_id, "What improvement is on Benchmark Z?")
    assert answer.unresolved is False
    assert "Benchmark Z" in answer.answer
    assert "Benchmark A" not in answer.answer


def test_mixed_language_question_requires_non_ascii_topic_coverage(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "mixed-language.txt"
    source.write_text("We use GPT for classification.", encoding="utf-8")
    paper = _paper(source, paper_id="mixed-language")
    _register(runtime, paper)

    answer = runtime.answer_paper(paper.paper_id, "GPT模型的样本量是多少？")
    assert answer.unresolved is True
    assert answer.evidence_ids == []


class _HallucinatingLLM:
    available = True
    settings = SimpleNamespace(llm_provider="fake", llm_model="hallucination-test")

    def complete_json(self, *, system: str, user: str):
        blocks = json.loads(user)
        return {
            "research_question": {
                "text": blocks[0]["text"].upper(),
                "quote": blocks[0]["text"],
                "block_id": blocks[0]["block_id"],
            },
            "method": None,
            "data_or_setting": None,
            "findings": [],
            "limitations": [],
        }


def test_llm_claim_must_be_an_exact_substring_of_its_quote(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "adversarial.txt"
    source.write_text(
        "We investigate deterministic software benchmarks for traceable research agents.",
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="adversarial-paper")
    _register(runtime, paper)
    runtime.reader.llm = _HallucinatingLLM()

    outcome = runtime.reader.read(paper)
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))
    assert all(claim.text != claim.text.upper() for claim in card.claims)
    codes = {
        ReaderDiagnostic.model_validate(runtime.store.get("reader_diagnostic", item_id)).code
        for item_id in outcome.diagnostic_ids
    }
    assert ReaderDiagnosticCode.LOCATOR_VALIDATION_FAILED in codes


def test_standard_reading_card_covers_task_contract_with_grounded_fields(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    pdf_path = _write_text_pdf(
        tmp_path / "standard-card.pdf",
        [
            "\n".join(
                [
                    "1 Introduction",
                    "We investigate whether traceable reading improves research agent reliability.",
                    "We propose a novel evidence-linked reading method for scientific papers.",
                    "We assume that every reported claim can be checked against its source text.",
                ]
            ),
            "\n".join(
                [
                    "2 Results",
                    "The method uses Dataset Alpha and compares with Baseline Beta "
                    "in a controlled study.",
                    "The independent variable is evidence linking and the dependent "
                    "variable is accuracy.",
                    "Accuracy and F1 are the evaluation metrics used in the benchmark.",
                    "We show that Results in Table 2 improve accuracy by 17 percent "
                    "over Baseline Beta.",
                    "Results in Figure 3 show that evidence lookup failures fall by 12 percent.",
                    "This method applies to born-digital English language research papers.",
                    "A failure case occurs when scanned pages contain no extractable text.",
                    "Source code is available at https://github.com/example/traceable-reader.",
                    "Related evidence follows the method reported by Smith et al. in 2024.",
                    "A limitation is that multilingual formula extraction remains incomplete.",
                ]
            ),
        ],
    )
    paper = _paper(pdf_path, paper_id="standard-card").model_copy(
        update={
            "authors": ["Ada Reader", "Lin Evidence"],
            "year": 2026,
            "version": PaperVersionKind.VERSION_OF_RECORD,
            "version_label": "Publisher version 1.0",
        }
    )
    _register(runtime, paper)
    runtime.store.put(
        "paper_open_access",
        paper.paper_id,
        {
            "paper_id": paper.paper_id,
            "project_id": paper.project_id,
            "status": "open_access",
            "fulltext_url": "https://example.invalid/standard-card.pdf",
            "license": "CC-BY-4.0",
            "source": "fake_m05",
            "checked_sources": ["fake_m05"],
            "diagnostics": [],
            "checked_at": "2026-08-23T00:00:00Z",
        },
        project_id=paper.project_id,
        partition=KnowledgePartition.PAPERS.value,
    )

    outcome = runtime.reader.read(
        paper,
        idea="Build a traceable reader that grounds claims in source locations.",
    )
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))

    assert card.citation is not None
    assert card.schema_version == "standard_v1"
    assert card.citation.source_paper_id == paper.paper_id
    assert card.citation.authors == paper.authors
    assert card.citation.doi == f"10.1000/{paper.paper_id}"
    assert card.paper_version == PaperVersionKind.VERSION_OF_RECORD
    assert card.paper_version_label == "Publisher version 1.0"
    assert card.access.record_available is True
    assert card.access.record_id == paper.paper_id
    assert card.access.status == "open_access"
    assert card.access.license == "CC-BY-4.0"
    assert card.full_text_hash == card.document_checksum
    assert card.full_text_hash is not None and card.full_text_hash.startswith("sha256:")

    grounded_sections = [
        card.research_questions,
        card.author_claims,
        card.methods,
        card.datasets,
        card.baselines,
        card.variables,
        card.evaluation_metrics,
        card.key_results,
        card.applicability,
        card.assumptions,
        card.limitation_claims,
        card.failure_cases,
        card.reproducibility_resources,
        card.author_claimed_innovations,
    ]
    assert all(section for section in grounded_sections)
    for claim in [claim for section in grounded_sections for claim in section]:
        assert claim.bindings
        assert all(binding.evidence_id in card.evidence_ids for binding in claim.bindings)

    table_result = next(
        claim for claim in card.key_results if "Table 2" in claim.text
    )
    table_locator = table_result.bindings[0].locator
    assert table_locator.page_number == 2
    assert table_locator.section == "2 Results"
    assert table_locator.table_label == "Table 2"
    figure_result = next(
        claim for claim in card.key_results if "Figure 3" in claim.text
    )
    figure_locator = figure_result.bindings[0].locator
    assert figure_locator.page_number == 2
    assert figure_locator.section == "2 Results"
    assert figure_locator.figure_label == "Figure 3"
    assert card.missing_resources
    assert not any("Source code" in item.description for item in card.missing_resources)
    assert any("Downloadable data" in item.description for item in card.missing_resources)
    assert len(card.unresolved_questions) == 1
    assert "current idea" in card.unresolved_questions[0].description
    assert card.follow_up_references
    assert card.reader_inferred_innovations
    assert card.reader_inferred_innovations[0].status.value == "hypothesis"
    assert card.idea_relation.relation == IdeaRelation.UNKNOWN
    assert card.idea_relation.status.value == "unknown"
    assert card.idea_relation.compared_idea_fingerprint is not None
    assert card.review.status == ReadingReviewStatus.PENDING
    assert card.review.evidence_ids == card.evidence_ids

    refreshed_access = runtime.store.get("paper_open_access", paper.paper_id)
    assert refreshed_access is not None
    refreshed_access["checked_at"] = "2026-08-24T00:00:00Z"
    runtime.store.put(
        "paper_open_access",
        paper.paper_id,
        refreshed_access,
        project_id=paper.project_id,
        partition=KnowledgePartition.PAPERS.value,
    )
    assert runtime.reader.read(
        paper,
        idea="Build a traceable reader that grounds claims in source locations.",
    ) == outcome

    tampered = card.model_dump(mode="json")
    unknown_dataset = {
        "claim_id": "reading_claim_unknown_dataset",
        "kind": "dataset",
        "text": "Dataset status is unknown.",
        "status": "unknown",
        "bindings": [],
        "confidence": 0,
    }
    tampered["claims"].append(unknown_dataset)
    tampered["datasets"].append(unknown_dataset)
    with pytest.raises(ValueError, match="matching kinds and decided evidence"):
        ReadingCard.model_validate(tampered)

    unknown_gap_evidence = card.model_dump(mode="json")
    unknown_gap_evidence["unresolved_questions"][0]["evidence_ids"] = [
        "ev_not_in_reading_card"
    ]
    with pytest.raises(ValueError, match="reference unknown evidence"):
        ReadingCard.model_validate(unknown_gap_evidence)

    contradictory_claim = card.model_dump(mode="json")
    dataset_claim_id = contradictory_claim["datasets"][0]["claim_id"]
    contradictory_claim["datasets"][0]["status"] = "refuted"
    next(
        claim
        for claim in contradictory_claim["claims"]
        if claim["claim_id"] == dataset_claim_id
    )["status"] = "refuted"
    with pytest.raises(ValueError, match="refuted reading claims require refuting"):
        ReadingCard.model_validate(contradictory_claim)

    unprojected_claim = card.model_dump(mode="json")
    unprojected_claim["datasets"] = []
    unprojected_claim["unresolved_questions"].append(
        {
            "kind": "dataset",
            "description": "Which dataset was used?",
            "reason": "The dataset is intentionally unset for this contract test.",
            "confidence": 0,
            "evidence_ids": [],
        }
    )
    with pytest.raises(ValueError, match="must project into matching sections"):
        ReadingCard.model_validate(unprojected_claim)

    value_and_gap = card.model_dump(mode="json")
    value_and_gap["unresolved_questions"].append(
        {
            "kind": "dataset",
            "description": "Which dataset was used?",
            "reason": "This gap contradicts the populated dataset section.",
            "confidence": 0,
            "evidence_ids": [],
        }
    )
    with pytest.raises(ValueError, match="cannot retain matching typed gaps"):
        ReadingCard.model_validate(value_and_gap)


class _IdeaRelationLLM:
    available = True
    settings = SimpleNamespace(llm_provider="fake", llm_model="idea-relation-test")

    def complete_json(self, *, system: str, user: str):
        blocks = json.loads(user)
        text = "Results show that evidence-linked reading improves traceability."
        return {
            "research_question": None,
            "author_claims": [],
            "method": None,
            "datasets": [],
            "baselines": [],
            "variables": [],
            "evaluation_metrics": [],
            "findings": [
                {
                    "text": text,
                    "quote": text,
                    "block_id": blocks[0]["block_id"],
                }
            ],
            "applicability": [],
            "assumptions": [],
            "limitations": [],
            "failure_cases": [],
            "reproducibility_resources": [],
            "author_innovations": [],
            "follow_up_references": [],
            "idea_relation": {
                "relation": "supports",
                "text": text,
                "quote": text,
                "block_id": blocks[0]["block_id"],
            },
        }


def test_idea_relation_requires_a_validated_source_quote(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "idea-relation.txt"
    source.write_text(
        "Results show that evidence-linked reading improves traceability.",
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="idea-relation")
    _register(runtime, paper)
    runtime.reader.llm = _IdeaRelationLLM()

    outcome = runtime.reader.read(
        paper,
        idea="Use evidence-linked reading to improve traceability.",
    )
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))

    assert card.idea_relation.relation == IdeaRelation.SUPPORTS
    assert card.idea_relation.status.value == "hypothesis"
    assert card.idea_relation.compared_idea == (
        "Use evidence-linked reading to improve traceability."
    )
    assert card.idea_relation.evidence_ids
    assert set(card.idea_relation.evidence_ids).issubset(card.evidence_ids)
    relation_claim = next(
        claim for claim in card.claims if claim.kind == "idea_relation:supports"
    )
    assert relation_claim.bindings[0].locator.start_offset == 0
    assert (
        relation_claim.bindings[0].comparison_fingerprint
        == card.idea_relation.compared_idea_fingerprint
    )

    other = runtime.reader.read(
        paper,
        idea="Reject evidence-linked reading as unrelated to traceability.",
    )
    other_card = ReadingCard.model_validate(runtime.store.get("reading_card", other.card_id))
    assert other.card_id != outcome.card_id
    assert other_card.idea_relation.compared_idea_fingerprint != (
        card.idea_relation.compared_idea_fingerprint
    )
    assert other_card.idea_relation.evidence_ids != card.idea_relation.evidence_ids

    changed_idea = card.model_dump(mode="json")
    changed_idea["idea_relation"]["compared_idea"] = "A different comparison idea."
    changed_idea["idea_relation"]["compared_idea_fingerprint"] = stable_id(
        "idea", "A different comparison idea."
    )
    with pytest.raises(ValueError, match="internal claim evidence"):
        ReadingCard.model_validate(changed_idea)

    competing_relations = card.model_dump(mode="json")
    extra_relation = dict(competing_relations["claims"][-1])
    extra_relation["claim_id"] = "reading_claim_competing_relation"
    extra_relation["kind"] = "idea_relation:conflicts"
    competing_relations["claims"].append(extra_relation)
    with pytest.raises(ValueError, match="internal claim evidence"):
        ReadingCard.model_validate(competing_relations)

    unknown_with_relation_claim = card.model_dump(mode="json")
    unknown_with_relation_claim["idea_relation"].update(
        {
            "relation": "unknown",
            "status": "unknown",
            "rationale": "No relation was established.",
            "evidence_ids": [],
            "confidence": 0,
        }
    )
    unknown_with_relation_claim["unresolved_questions"].append(
        {
            "kind": "idea_relation",
            "description": "Which relation applies to the current idea?",
            "reason": "The relation is intentionally unset for this contract test.",
            "confidence": 0,
            "evidence_ids": [],
        }
    )
    with pytest.raises(ValueError, match="cannot retain relation claims"):
        ReadingCard.model_validate(unknown_with_relation_claim)


def test_m05_fulltext_url_is_metadata_and_is_not_read_as_a_local_file(
    runtime: AutoResearchApplication,
    project,
):
    paper = _paper(None, paper_id="oa-entry-only").model_copy(
        update={
            "abstract": (
                "We investigate an abstract-only method. Results show a bounded finding."
            )
        }
    )
    _register(runtime, paper)
    runtime.store.put(
        "paper_open_access",
        paper.paper_id,
        {
            "paper_id": paper.paper_id,
            "project_id": paper.project_id,
            "status": "open_access",
            "fulltext_url": "https://example.invalid/legal-entry",
            "license": "CC-BY-4.0",
            "source": "fake_m05",
            "checked_sources": ["fake_m05"],
            "diagnostics": [],
            "checked_at": "2026-08-23T00:00:00Z",
        },
        project_id=paper.project_id,
        partition=KnowledgePartition.PAPERS.value,
    )

    outcome = runtime.reader.read(paper)
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))

    assert card.source_scope == ReadingSourceScope.ABSTRACT
    assert card.access.fulltext_url == "https://example.invalid/legal-entry"
    assert card.full_text_hash is None
    assert any("authorized full text" in item.description for item in card.unresolved_questions)


def test_deterministic_reader_does_not_turn_negated_absence_into_supported_facts(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "negated-fields.txt"
    source.write_text(
        " ".join(
            [
                "We investigate conservative extraction for conceptual research papers.",
                "No datasets were used in this conceptual paper.",
                "The method was not compared with any baselines.",
                "The study did not use accuracy as an evaluation metric.",
                "This method is not applicable to clinical data.",
                "No assumptions were made about access to annotated labels.",
                "No failure cases were observed during this conceptual discussion.",
                "The source code is not available for this study.",
                "No innovations were claimed by the authors.",
                "There were no limitations reported by the authors.",
                "Results describe a conservative evidence gap without a performance claim.",
            ]
        ),
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="negated-fields")
    _register(runtime, paper)

    outcome = runtime.reader.read(paper)
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))

    assert card.datasets == []
    assert card.baselines == []
    assert card.evaluation_metrics == []
    assert len(card.applicability) == 1
    assert "not applicable" in card.applicability[0].text
    assert card.assumptions == []
    assert card.failure_cases == []
    assert card.limitation_claims == []
    assert card.reproducibility_resources == []
    assert card.author_claimed_innovations == []
    assert len(card.missing_resources) == 4


def test_common_negative_wording_is_not_treated_as_a_positive_reading_field():
    cases = (
        ("method", "No approach was proposed."),
        ("method", "Neither method nor approach was proposed."),
        ("method", "We propose no new method in this conceptual study."),
        ("method", "No domain-specific method was proposed."),
        ("method", "No dedicated retrieval method was proposed."),
        ("dataset", "No benchmarks were used."),
        ("dataset", "No participants were enrolled."),
        ("dataset", "The study did not recruit participants."),
        ("dataset", "The benchmark data are unavailable."),
        ("dataset", "No external dataset was used."),
        ("dataset", "No clinical dataset was used."),
        ("dataset", "No training data were used."),
        ("dataset", "No real-world dataset was used."),
        ("baseline", "No comparison was made against any baseline."),
        ("baseline", "No external baseline was used."),
        ("baseline", "No competing baseline was used."),
        ("evaluation_metric", "No accuracy metric was reported."),
        ("evaluation_metric", "No standard evaluation metric was used."),
        ("evaluation_metric", "No conventional evaluation metric was used."),
        ("variable", "No controlled variables were used."),
        ("assumption", "No additional assumptions were made."),
        ("limitation", "No major limitations were reported."),
        ("failure_case", "No practical failure cases were observed."),
        ("author_innovation", "The method lacks novelty."),
        ("author_innovation", "We propose no new method in this conceptual study."),
        ("reproducibility_resource", "No source code is available on GitHub."),
        ("reproducibility_resource", "No official GitHub repository is available."),
        ("reproducibility_resource", "The GitHub repository is unavailable."),
        (
            "reproducibility_resource",
            "The GitHub repository is temporarily unavailable.",
        ),
        (
            "reproducibility_resource",
            "The GitHub repository remains temporarily unavailable.",
        ),
        ("method", "本研究未提出新的方法。"),
        ("dataset", "本研究未使用任何数据集。"),
        ("baseline", "该方法未与任何基线比较。"),
        ("evaluation_metric", "实验未报告准确率指标。"),
        ("author_innovation", "该方法缺乏创新性。"),
    )
    for kind, quote in cases:
        assert PaperReaderService._reject_negated_field(kind, quote), (kind, quote)

    assert not PaperReaderService._reject_negated_field(
        "method", "The approach was proposed and evaluated."
    )
    assert not PaperReaderService._reject_negated_field(
        "dataset", "The benchmark was used for evaluation."
    )
    assert not PaperReaderService._reject_negated_field(
        "author_innovation", "The method demonstrates novelty."
    )
    assert not PaperReaderService._reject_negated_field(
        "method", "本研究提出新的方法并完成评估。"
    )
    for positive_method in (
        "The study uses a retrieval method in the experiment.",
        "The paper proposes a retrieval approach.",
        "The authors applied a retrieval model.",
    ):
        assert PaperReaderService._field_has_positive_semantics(
            "method", positive_method
        ), positive_method
    positive_mixed_clauses = (
        (
            "dataset",
            "The study did not recruit participants but used Dataset Alpha.",
        ),
        (
            "dataset",
            "The benchmark was not used for training but was used for evaluation.",
        ),
        (
            "baseline",
            "No comparison was made against Baseline A, but Baseline B was used.",
        ),
        (
            "evaluation_metric",
            "No accuracy metric was reported, but F1 was reported.",
        ),
        (
            "evaluation_metric",
            "Accuracy was not used for training but was used as the evaluation metric.",
        ),
        (
            "dataset",
            "本研究未招募受试者，但使用了公开数据集。",
        ),
        (
            "reproducibility_resource",
            "Source code is available, but data are not available.",
        ),
    )
    for kind, quote in positive_mixed_clauses:
        assert not PaperReaderService._reject_negated_field(kind, quote), (kind, quote)

    still_negative = (
        (
            "dataset",
            "No external dataset was used, but the proposed method was used by all participants.",
        ),
        (
            "evaluation_metric",
            "No accuracy metric was reported, but runtime was reported in the appendix.",
        ),
    )
    for kind, quote in still_negative:
        assert PaperReaderService._reject_negated_field(kind, quote), (kind, quote)

    natural_positive_mixed = (
        (
            "dataset",
            "The benchmark was not used for training, but evaluation relied on Dataset Alpha.",
        ),
        (
            "evaluation_metric",
            "Accuracy was not used for training, but F1 reached 0.91.",
        ),
    )
    for kind, quote in natural_positive_mixed:
        assert not PaperReaderService._reject_negated_field(kind, quote), (kind, quote)


def test_fallback_requires_positive_field_semantics(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    cases = (
        (
            "No experiment was conducted.",
            "methods",
            (
                "This review examines evidence extraction reports.",
                "Results summarize document coverage.",
            ),
        ),
        (
            "The review method was not compared with prior systems.",
            "baselines",
            (
                "This review examines evidence extraction reports.",
                "Results summarize document coverage.",
            ),
        ),
        (
            "No supplementary material was provided.",
            "reproducibility_resources",
            (
                "This review examines evidence extraction reports.",
                "Results summarize document coverage.",
            ),
        ),
        (
            "However, the review achieved high coverage.",
            "limitation_claims",
            (
                "This review examines evidence extraction reports.",
                "Results summarize document coverage.",
            ),
        ),
        (
            "We propose using the standard BERT baseline for organization.",
            "author_claimed_innovations",
            (
                "This review examines evidence extraction reports.",
                "Results summarize document coverage.",
            ),
        ),
        (
            "This study did not investigate any research question.",
            "research_questions",
            ("Results summarize document coverage.",),
        ),
        (
            "No experimental result was reported by the study.",
            "key_results",
            ("We examine whether evidence extraction reports are traceable.",),
        ),
    )
    for index, (sentence, field_name, supporting_sentences) in enumerate(cases):
        source = tmp_path / f"positive-semantics-{index}.txt"
        source.write_text(
            " ".join([*supporting_sentences, sentence]),
            encoding="utf-8",
        )
        paper = _paper(source, paper_id=f"positive-semantics-{index}")
        _register(runtime, paper)

        outcome = runtime.reader.read(paper)
        card = ReadingCard.model_validate(
            runtime.store.get("reading_card", outcome.card_id)
        )

        assert getattr(card, field_name) == [], (sentence, field_name)


class _NegatedFieldsLLM:
    available = True
    settings = SimpleNamespace(llm_provider="fake", llm_model="negation-test")

    def complete_json(self, *, system: str, user: str):
        block_id = json.loads(user)[0]["block_id"]

        def item(text: str) -> dict[str, str]:
            return {"text": text, "quote": text, "block_id": block_id}

        return {
            "research_question": None,
            "author_claims": [],
            "method": None,
            "datasets": [item("No datasets were used in this conceptual paper.")],
            "baselines": [item("The method was not compared with any baselines.")],
            "variables": [],
            "evaluation_metrics": [
                item("The study did not use accuracy as an evaluation metric.")
            ],
            "findings": [],
            "applicability": [
                item("This method is not applicable to clinical data.")
            ],
            "assumptions": [
                item("No assumptions were made about access to annotated labels.")
            ],
            "limitations": [
                item("There were no limitations reported by the authors.")
            ],
            "failure_cases": [
                item("No failure cases were observed during this conceptual discussion.")
            ],
            "reproducibility_resources": [
                item("The source code is not available for this study.")
            ],
            "author_innovations": [
                item("No innovations were claimed by the authors.")
            ],
            "follow_up_references": [],
            "idea_relation": None,
        }


def test_llm_reader_rejects_negated_positive_fields(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "llm-negated-fields.txt"
    source.write_text(
        " ".join(
            [
                "We investigate conservative extraction for conceptual research papers.",
                "No datasets were used in this conceptual paper.",
                "The method was not compared with any baselines.",
                "The study did not use accuracy as an evaluation metric.",
                "This method is not applicable to clinical data.",
                "No assumptions were made about access to annotated labels.",
                "No failure cases were observed during this conceptual discussion.",
                "The source code is not available for this study.",
                "No innovations were claimed by the authors.",
                "There were no limitations reported by the authors.",
                "Results describe a conservative evidence gap without a performance claim.",
            ]
        ),
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="llm-negated-fields")
    _register(runtime, paper)
    runtime.reader.llm = _NegatedFieldsLLM()

    outcome = runtime.reader.read(paper)
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))

    assert card.datasets == []
    assert card.baselines == []
    assert card.evaluation_metrics == []
    assert len(card.applicability) == 1
    assert "not applicable" in card.applicability[0].text
    assert card.assumptions == []
    assert card.limitation_claims == []
    assert card.failure_cases == []
    assert card.reproducibility_resources == []
    assert card.author_claimed_innovations == []
    codes = {
        ReaderDiagnostic.model_validate(runtime.store.get("reader_diagnostic", item_id)).code
        for item_id in outcome.diagnostic_ids
    }
    assert ReaderDiagnosticCode.LOCATOR_VALIDATION_FAILED in codes


def test_mixed_polarity_boundaries_and_partial_resources_remain_grounded(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "mixed-polarity.txt"
    source.write_text(
        " ".join(
            [
                "We investigate multilingual evidence extraction for research papers.",
                "The method applies to English papers but not Chinese papers.",
                "A limitation is that the method does not generalize to Chinese text.",
                "Source code is available, but data are not available.",
                "Results show a reproducible English benchmark outcome.",
            ]
        ),
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="mixed-polarity")
    _register(runtime, paper)

    outcome = runtime.reader.read(paper)
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))

    assert any("not Chinese" in claim.text for claim in card.applicability)
    assert any("does not generalize" in claim.text for claim in card.limitation_claims)
    assert any("Source code is available" in claim.text for claim in card.reproducibility_resources)
    assert any("Downloadable data" in gap.description for gap in card.missing_resources)


class _RepeatedQuoteLLM:
    available = True
    settings = SimpleNamespace(llm_provider="fake", llm_model="repeated-quote-test")

    def complete_json(self, *, system: str, user: str):
        block_id = json.loads(user)[0]["block_id"]
        repeated = "A repeated assertion appears in this study."
        return {
            "research_question": None,
            "author_claims": [
                {"text": repeated, "quote": repeated, "block_id": block_id}
            ],
            "method": None,
            "datasets": [],
            "baselines": [],
            "variables": [],
            "evaluation_metrics": [],
            "findings": [],
            "applicability": [],
            "assumptions": [],
            "limitations": [],
            "failure_cases": [],
            "reproducibility_resources": [],
            "author_innovations": [],
            "follow_up_references": [],
            "idea_relation": None,
        }


def test_llm_rejects_a_quote_that_is_not_unique_within_its_block(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    repeated = "A repeated assertion appears in this study."
    source = tmp_path / "repeated-quote.txt"
    source.write_text(
        "\n".join(
            [
                "1 Methods",
                repeated,
                "2 Results",
                repeated,
                "Results show one unique traceable outcome for the benchmark.",
            ]
        ),
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="repeated-quote")
    _register(runtime, paper)
    runtime.reader.llm = _RepeatedQuoteLLM()

    outcome = runtime.reader.read(paper)
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))

    assert card.author_claims == []
    assert any(item.kind == "author_claim" for item in card.unresolved_questions)
    codes = {
        ReaderDiagnostic.model_validate(runtime.store.get("reader_diagnostic", item_id)).code
        for item_id in outcome.diagnostic_ids
    }
    assert ReaderDiagnosticCode.LOCATOR_VALIDATION_FAILED in codes


def test_locator_uses_nearest_section_and_rejects_incidental_table_mentions(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    source = tmp_path / "multiple-sections.txt"
    result_quote = "Results in Table 4 show a 9 percent improvement on the test set."
    incidental_quote = "Unlike Table 2, no table result is reported for this ablation."
    source.write_text(
        "\n".join(
            [
                "1 Methods",
                "The method uses a controlled comparison with fixed inputs.",
                "2 Results",
                result_quote,
                incidental_quote,
            ]
        ),
        encoding="utf-8",
    )
    paper = _paper(source, paper_id="multiple-sections")
    parsed = runtime.reader.parser.parse(paper)
    block = parsed.blocks[0]

    result_locator = runtime.reader.parser.locator_for(
        parsed.document,
        block,
        result_quote,
    )
    incidental_locator = runtime.reader.parser.locator_for(
        parsed.document,
        block,
        incidental_quote,
    )

    assert result_locator.section == "2 Results"
    assert result_locator.table_label == "Table 4"
    assert incidental_locator.section == "2 Results"
    assert incidental_locator.table_label is None
    runtime.reader.parser.validate_locator(parsed.document, result_locator, result_quote)
    runtime.reader.parser.validate_locator(
        parsed.document,
        incidental_locator,
        incidental_quote,
    )

    negative_result = "Table 2 shows no improvement for the smallest test subset."
    unlike_baseline = "Unlike the baseline, Table 5 reports higher recall for rare labels."
    direct_source = tmp_path / "direct-table-results.txt"
    direct_source.write_text(
        "\n".join(["3 Analysis", negative_result, unlike_baseline]),
        encoding="utf-8",
    )
    direct_parsed = runtime.reader.parser.parse(
        _paper(direct_source, paper_id="direct-table-results")
    )
    direct_block = direct_parsed.blocks[0]
    assert runtime.reader.parser.locator_for(
        direct_parsed.document,
        direct_block,
        negative_result,
    ).table_label == "Table 2"
    assert runtime.reader.parser.locator_for(
        direct_parsed.document,
        direct_block,
        unlike_baseline,
    ).table_label == "Table 5"

    cross_page_quote = "Results in Table 8 show a 6 percent gain on the final benchmark."
    cross_page = _write_text_pdf(
        tmp_path / "cross-page-section.pdf",
        [
            "2 Results\nThis section reports the primary evaluation.",
            cross_page_quote,
        ],
    )
    cross_parsed = runtime.reader.parser.parse(
        _paper(cross_page, paper_id="cross-page-section")
    )
    cross_block = next(block for block in cross_parsed.blocks if block.page_number == 2)
    cross_locator = runtime.reader.parser.locator_for(
        cross_parsed.document,
        cross_block,
        cross_page_quote,
    )
    assert cross_locator.page_number == 2
    assert cross_locator.section == "2 Results"
    assert cross_locator.table_label == "Table 8"


def test_no_open_fulltext_status_does_not_ask_for_a_nonexistent_location_license(
    runtime: AutoResearchApplication,
    project,
):
    paper = _paper(None, paper_id="no-open-fulltext").model_copy(
        update={
            "abstract": "We investigate access records. Results describe an abstract finding."
        }
    )
    _register(runtime, paper)
    runtime.store.put(
        "paper_open_access",
        paper.paper_id,
        {
            "paper_id": paper.paper_id,
            "project_id": paper.project_id,
            "status": "no_open_fulltext_found",
            "fulltext_url": None,
            "license": None,
            "source": None,
            "checked_sources": ["unpaywall", "openalex"],
            "diagnostics": [],
            "checked_at": "2026-08-23T00:00:00Z",
        },
        project_id=paper.project_id,
        partition=KnowledgePartition.PAPERS.value,
    )

    outcome = runtime.reader.read(paper)
    card = ReadingCard.model_validate(runtime.store.get("reading_card", outcome.card_id))
    reasons = [item.description for item in card.unresolved_questions]

    assert any("legal open full-text" in item for item in reasons)
    assert not any("license applies to the discovered" in item for item in reasons)


def test_standard_contract_rejects_empty_cards_and_contradictory_access_records():
    with pytest.raises(ValueError, match="text or abstract provenance"):
        ReadingCard(
            project_id="demo",
            paper_id="empty-standard-card",
            research_question="unknown",
            method="unknown",
            data_or_setting="unknown",
            findings=["unknown"],
            limitations=["unknown"],
            locators=[],
            evidence_ids=[],
            confidence=0,
            schema_version="standard_v1",
            citation={
                "source_paper_id": "empty-standard-card",
                "text": "Unknown author (n.d.). Empty card.",
                "title": "Empty card",
            },
        )

    with pytest.raises(ValueError, match="cannot claim a location or license"):
        ReadingAccessSnapshot(
            record_available=True,
            record_id="paper-1",
            status="no_open_fulltext_found",
            fulltext_url="https://example.invalid/contradiction.pdf",
            license="CC-BY-4.0",
            checked_sources=["openalex"],
        )

    with pytest.raises(ValueError, match="checked_sources or diagnostics"):
        ReadingAccessSnapshot(
            record_available=True,
            record_id="paper-1",
            status="no_open_fulltext_found",
        )
