from __future__ import annotations

import sqlite3
from collections import Counter
from pathlib import Path

import pytest

from autoresearch.application import AutoResearchApplication, ResumableRunError
from autoresearch.config import Settings
from autoresearch.contracts import (
    LifecycleState,
    PaperRecord,
    ProjectCreate,
    RunRequest,
    RunStatus,
)


def _seed(paper_id: str, path: Path) -> PaperRecord:
    return PaperRecord(
        paper_id=paper_id,
        project_id="reader-graph",
        title=f"Reader graph paper {paper_id}",
        abstract="",
        doi=f"10.1000/{paper_id}",
        url=f"https://example.invalid/{paper_id}",
        source="user_seed",
        source_record_id=paper_id,
        full_text_path=str(path),
    )


def test_reader_batch_continues_after_permanent_parse_failure(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    good_one = tmp_path / "good-one.txt"
    bad = tmp_path / "bad.txt"
    good_two = tmp_path / "good-two.txt"
    good_one.write_text(
        "We propose a deterministic method. Results show improved traceability on Benchmark A.",
        encoding="utf-8",
    )
    bad.write_text("", encoding="utf-8")
    good_two.write_text(
        "We evaluate a provenance method. Results show improved recovery on Benchmark B.",
        encoding="utf-8",
    )
    papers = [
        _seed("good-one", good_one).model_copy(update={"project_id": "demo"}),
        _seed("bad", bad).model_copy(update={"project_id": "demo"}),
        _seed("good-two", good_two).model_copy(update={"project_id": "demo"}),
    ]

    result = runtime.run(
        RunRequest(project_id="demo", idea="Test traceable reading.", seed_papers=papers)
    )
    state = result["state"]
    assert state["reader_completed_paper_ids"] == ["good-one", "good-two"]
    assert state["reader_failed_paper_ids"] == ["bad"]
    assert len(state["reading_card_ids"]) == 2
    assert len(state["parsed_document_ids"]) == 3
    assert state["reader_current_paper_id"] is None


def test_all_reader_failures_block_before_innovation(
    runtime: AutoResearchApplication,
    project,
    tmp_path: Path,
):
    first = tmp_path / "empty-one.txt"
    second = tmp_path / "empty-two.txt"
    first.write_text("", encoding="utf-8")
    second.write_text("", encoding="utf-8")
    papers = [
        _seed("empty-one", first).model_copy(update={"project_id": "demo"}),
        _seed("empty-two", second).model_copy(update={"project_id": "demo"}),
    ]

    result = runtime.run(
        RunRequest(project_id="demo", idea="Test failure closure.", seed_papers=papers)
    )
    state = result["state"]
    assert result["status"] == RunStatus.BLOCKED
    assert state["lifecycle_state"] == LifecycleState.WAITING_EVIDENCE
    assert state["reading_card_ids"] == []
    assert state["innovation_ids"] == []
    assert state["reader_failed_paper_ids"] == ["empty-one", "empty-two"]


def test_application_continues_failed_reader_checkpoint_after_restart(tmp_path: Path):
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
    source_paths = []
    papers = []
    for index in range(3):
        source = tmp_path / f"resume-{index}.txt"
        source.write_text(
            (
                f"We propose traceable method {index}. Results show reproducible improvement "
                f"on Benchmark {index}. A limitation remains for domain {index}. "
            )
            * 12,
            encoding="utf-8",
        )
        source_paths.append(source)
        papers.append(_seed(f"resume-{index}", source))

    calls: Counter[str] = Counter()
    failed_once = False
    first_app = AutoResearchApplication(settings)
    first_app.create_project(
        ProjectCreate(
            project_id="reader-graph",
            title="Reader graph checkpoint test",
            idea="Verify reader checkpoint recovery.",
        )
    )
    first_read = first_app.reader.read

    def flaky_read(paper: PaperRecord, *, idea: str = ""):
        nonlocal failed_once
        calls[paper.paper_id] += 1
        outcome = first_read(paper, idea=idea)
        if paper.paper_id == "resume-1" and not failed_once:
            failed_once = True
            raise RuntimeError("transient reader worker failure")
        return outcome

    first_app.reader.read = flaky_read
    try:
        with pytest.raises(ResumableRunError) as caught:
            first_app.run(
                RunRequest(
                    project_id="reader-graph",
                    idea="Verify reader checkpoint recovery.",
                    seed_papers=papers,
                )
            )
        run_id = caught.value.record["run_id"]
        assert caught.value.record["resumable"] is True
        assert caught.value.record["state"]["reader_cursor"] == 1
        assert caught.value.record["state"]["lifecycle_state"] == "literature_searched"
        assert caught.value.record["state"]["run_status"] == "failed"
        assert caught.value.record["state"]["paper_ids"] == [
            "resume-0",
            "resume-1",
            "resume-2",
        ]
        progress = first_app.graph_state(run_id)["reader_progress"]
        assert progress["reader_current_paper_id"] == "resume-1"
        assert progress["reader_completed_paper_ids"] == ["resume-0"]
    finally:
        first_app.close()

    second_app = AutoResearchApplication(settings)
    second_read = second_app.reader.read

    def recovered_read(paper: PaperRecord, *, idea: str = ""):
        calls[paper.paper_id] += 1
        return second_read(paper, idea=idea)

    second_app.reader.read = recovered_read
    try:
        result = second_app.continue_run(run_id)
        state = result["state"]
        assert state["reader_completed_paper_ids"] == [
            "resume-0",
            "resume-1",
            "resume-2",
        ]
        assert state["reader_cursor"] == 3
        assert state["reader_current_paper_id"] is None
        assert calls == Counter({"resume-1": 2, "resume-0": 1, "resume-2": 1})
        completion_events = [
            event
            for event in second_app.store.events("reader-graph")
            if event["event_type"] == "reader.paper_completed"
        ]
        assert len(completion_events) == 3
        assert len(second_app.store.list("reading_card", project_id="reader-graph")) == 3
    finally:
        second_app.close()

    with sqlite3.connect(settings.checkpoint_path) as connection:
        serialized = bytearray()
        for table in ("checkpoints", "writes"):
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()
            if not exists:
                continue
            for row in connection.execute(f'SELECT * FROM "{table}"'):
                for value in row:
                    if isinstance(value, bytes):
                        serialized.extend(value)
                    elif isinstance(value, str):
                        serialized.extend(value.encode())
    for source in source_paths:
        assert source.read_bytes() not in serialized
