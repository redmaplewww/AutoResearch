from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from autoresearch.agents.base import WorkflowState
from autoresearch.contracts import (
    AgentId,
    ArtifactRef,
    HandoffEnvelope,
    KnowledgePartition,
    LifecycleState,
    PaperRecord,
    ReaderDiagnostic,
    ReaderDiagnosticCode,
    ReadingCard,
    ResearchState,
    RunStatus,
    stable_id,
    utc_now,
)
from autoresearch.handoffs import HandoffService
from autoresearch.reader_service import PaperReaderService
from autoresearch.state_machine import StateMachine
from autoresearch.storage import RecordStore


class PaperReaderAgent:
    agent_id = AgentId.PAPER_READER

    def __init__(
        self,
        store: RecordStore,
        reader: PaperReaderService,
        handoffs: HandoffService,
        state_machine: StateMachine,
    ):
        self.store = store
        self.reader = reader
        self.handoffs = handoffs
        self.state_machine = state_machine

    @staticmethod
    def _next_cursor(state: ResearchState) -> int:
        finished = {
            *state.reader_completed_paper_ids,
            *state.reader_failed_paper_ids,
        }
        for index, paper_id in enumerate(state.paper_ids):
            if paper_id not in finished:
                return index
        return len(state.paper_ids)

    def prepare_batch(self, raw_state: WorkflowState) -> dict:
        state = ResearchState.model_validate(raw_state)
        self.handoffs.accept(
            state.handoff or {},
            expected_receiver=self.agent_id,
            project_id=state.project_id,
            run_id=state.run_id,
        )
        cursor = self._next_cursor(state)
        current = state.paper_ids[cursor] if cursor < len(state.paper_ids) else None
        return state.model_copy(
            update={
                "reader_cursor": cursor,
                "reader_current_paper_id": current,
                "last_agent": self.agent_id,
                "updated_at": utc_now(),
            }
        ).model_dump(mode="json")

    def _missing_paper_diagnostic(self, state: ResearchState, paper_id: str) -> ReaderDiagnostic:
        diagnostic = ReaderDiagnostic(
            diagnostic_id=stable_id(
                "reader_diag",
                state.project_id,
                paper_id,
                ReaderDiagnosticCode.PAPER_RECORD_MISSING.value,
                "record_load",
            ),
            project_id=state.project_id,
            paper_id=paper_id,
            code=ReaderDiagnosticCode.PAPER_RECORD_MISSING,
            stage="record_load",
            message="The registered paper record disappeared before reading.",
            resolution="Restore the paper record or rerun paper search.",
        )
        raw_existing = self.store.get("reader_diagnostic", diagnostic.diagnostic_id)
        if raw_existing is None:
            self.store.put(
                "reader_diagnostic",
                diagnostic.diagnostic_id,
                diagnostic,
                project_id=state.project_id,
                partition=KnowledgePartition.PAPERS.value,
            )
            return diagnostic
        existing = ReaderDiagnostic.model_validate(raw_existing)
        expected = diagnostic.model_dump(mode="json", exclude={"created_at"})
        actual = existing.model_dump(mode="json", exclude={"created_at"})
        if actual != expected:
            raise ValueError(f"stable reader diagnostic collision: {diagnostic.diagnostic_id}")
        return existing

    def _diagnostic_messages(self, diagnostic_ids: list[str]) -> list[str]:
        messages: list[str] = []
        for diagnostic_id in diagnostic_ids:
            raw = self.store.get("reader_diagnostic", diagnostic_id)
            if raw is None:
                continue
            item = ReaderDiagnostic.model_validate(raw)
            messages.append(f"reader[{item.paper_id}] {item.code.value}: {item.message}")
        return messages

    def read_one_paper(self, raw_state: WorkflowState) -> dict:
        state = ResearchState.model_validate(raw_state)
        if state.reader_cursor >= len(state.paper_ids):
            return state.model_copy(
                update={"reader_current_paper_id": None, "updated_at": utc_now()}
            ).model_dump(mode="json")

        paper_id = state.paper_ids[state.reader_cursor]
        raw_paper = self.store.get("paper", paper_id)
        if raw_paper is None:
            missing = self._missing_paper_diagnostic(state, paper_id)
            document_ids = state.parsed_document_ids
            card_ids = state.reading_card_ids
            evidence_ids = state.evidence_ids
            completed_ids = state.reader_completed_paper_ids
            failed_ids = list(dict.fromkeys([*state.reader_failed_paper_ids, paper_id]))
            diagnostic_ids = list(
                dict.fromkeys([*state.reader_diagnostic_ids, missing.diagnostic_id])
            )
            new_diagnostic_ids = [missing.diagnostic_id]
        else:
            paper = PaperRecord.model_validate(raw_paper)
            outcome = self.reader.read(paper, idea=state.idea)
            document_ids = list(
                dict.fromkeys([*state.parsed_document_ids, outcome.document_id])
            )
            card_ids = list(
                dict.fromkeys(
                    [*state.reading_card_ids, *([outcome.card_id] if outcome.card_id else [])]
                )
            )
            evidence_ids = list(dict.fromkeys([*state.evidence_ids, *outcome.evidence_ids]))
            diagnostic_ids = list(
                dict.fromkeys([*state.reader_diagnostic_ids, *outcome.diagnostic_ids])
            )
            new_diagnostic_ids = outcome.diagnostic_ids
            if outcome.succeeded:
                completed_ids = list(
                    dict.fromkeys([*state.reader_completed_paper_ids, paper_id])
                )
                failed_ids = state.reader_failed_paper_ids
            else:
                completed_ids = state.reader_completed_paper_ids
                failed_ids = list(dict.fromkeys([*state.reader_failed_paper_ids, paper_id]))

        next_cursor = state.reader_cursor + 1
        next_paper = (
            state.paper_ids[next_cursor] if next_cursor < len(state.paper_ids) else None
        )
        new_diagnostics = self._diagnostic_messages(new_diagnostic_ids)
        diagnostics = list(dict.fromkeys([*state.diagnostics, *new_diagnostics]))[-100:]
        return state.model_copy(
            update={
                "parsed_document_ids": document_ids,
                "reading_card_ids": card_ids,
                "reader_cursor": next_cursor,
                "reader_current_paper_id": next_paper,
                "reader_completed_paper_ids": completed_ids,
                "reader_failed_paper_ids": failed_ids,
                "reader_diagnostic_ids": diagnostic_ids,
                "evidence_ids": evidence_ids,
                "diagnostics": diagnostics,
                "last_agent": self.agent_id,
                "updated_at": utc_now(),
            }
        ).model_dump(mode="json")

    @staticmethod
    def _route_batch(raw_state: WorkflowState) -> str:
        state = ResearchState.model_validate(raw_state)
        return "read" if state.reader_cursor < len(state.paper_ids) else "finalize"

    def finalize_batch(self, raw_state: WorkflowState) -> dict:
        state = ResearchState.model_validate(raw_state)
        cards = [
            ReadingCard.model_validate(raw)
            for card_id in state.reading_card_ids
            if (raw := self.store.get("reading_card", card_id)) is not None
        ]
        if not cards:
            target = self.state_machine.transition(
                state.lifecycle_state, LifecycleState.WAITING_EVIDENCE
            )
            return state.model_copy(
                update={
                    "lifecycle_state": target,
                    "run_status": RunStatus.BLOCKED,
                    "blockers": [
                        *state.blockers,
                        "No paper produced an evidence-backed reading card.",
                    ],
                    "handoff": None,
                    "reader_current_paper_id": None,
                    "last_agent": self.agent_id,
                    "updated_at": utc_now(),
                }
            ).model_dump(mode="json")

        innovations = self.reader.mine_innovations(state.project_id, state.idea, cards)
        target = self.state_machine.transition(
            state.lifecycle_state, LifecycleState.LITERATURE_READ
        )
        artifacts = [
            ArtifactRef(
                artifact_id=card.card_id,
                kind="reading_card",
                summary=card.findings[0][:300],
            )
            for card in cards
        ] + [
            ArtifactRef(
                artifact_id=item.innovation_id,
                kind="innovation_candidate",
                summary=item.statement[:300],
            )
            for item in innovations
        ]
        reading_evidence_ids = list(
            dict.fromkeys(evidence_id for card in cards for evidence_id in card.evidence_ids)
        )
        handoff_evidence_ids = list(
            dict.fromkeys([*reading_evidence_ids, *state.evidence_ids])
        )[:100]
        handoff = self.handoffs.issue(
            HandoffEnvelope(
                handoff_id=stable_id(
                    "handoff",
                    state.project_id,
                    state.run_id,
                    self.agent_id.value,
                    AgentId.REVIEWER.value,
                    *state.reading_card_ids,
                    *[item.innovation_id for item in innovations],
                ),
                project_id=state.project_id,
                run_id=state.run_id,
                from_agent=self.agent_id,
                to_agent=AgentId.REVIEWER,
                objective="Audit reading provenance and decide whether planning may proceed.",
                expected_output="Gate-backed review report with required changes.",
                artifact_refs=artifacts[:20],
                evidence_ids=handoff_evidence_ids,
                constraints=[
                    "A hypothesis is not a novelty finding",
                    "Every reading claim must retain a validated source locator",
                    "Insufficient evidence must block progression",
                ],
                bounded_context=(
                    f"cards={len(cards)}; candidates={len(innovations)}; "
                    f"reader_failures={len(state.reader_failed_paper_ids)}"
                ),
            )
        )
        return state.model_copy(
            update={
                "lifecycle_state": target,
                "innovation_ids": [item.innovation_id for item in innovations],
                "handoff": handoff.model_dump(mode="json"),
                "reader_current_paper_id": None,
                "last_agent": self.agent_id,
                "updated_at": utc_now(),
            }
        ).model_dump(mode="json")

    def build_graph(self):
        builder = StateGraph(WorkflowState)
        builder.add_node("prepare_batch", self.prepare_batch)
        builder.add_node("read_one_paper", self.read_one_paper)
        builder.add_node("finalize_batch", self.finalize_batch)
        builder.add_edge(START, "prepare_batch")
        builder.add_conditional_edges(
            "prepare_batch",
            self._route_batch,
            {"read": "read_one_paper", "finalize": "finalize_batch"},
        )
        builder.add_conditional_edges(
            "read_one_paper",
            self._route_batch,
            {"read": "read_one_paper", "finalize": "finalize_batch"},
        )
        builder.add_edge("finalize_batch", END)
        return builder.compile()
