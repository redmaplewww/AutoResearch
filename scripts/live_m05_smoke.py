"""Opt-in live M05 smoke checks.

This script never runs as part of pytest and never prompts for credentials.
PowerShell setup uses the existing environment names:

    $env:UNPAYWALL_EMAIL="<your-email>"
    $env:LLM_API_KEY="<your-key>"
    $env:LLM_BASE_URL="<existing-llm-base-url>"
    $env:LLM_MODEL="<existing-llm-model>"
    $env:LLM_PROVIDER="<existing-llm-provider>"

    python scripts/live_m05_smoke.py --oa-only --doi "<real-doi>"
    python scripts/live_m05_smoke.py --e2e --idea "<research question>"
"""

from __future__ import annotations

import argparse
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from autoresearch.application import AutoResearchApplication
from autoresearch.config import get_settings
from autoresearch.contracts import (
    OpenAccessStatus,
    PaperRecord,
    ProjectCreate,
    ResearchState,
    RunStatus,
)
from autoresearch.open_access_service import OPEN_ACCESS_RECORD_KIND

DEFAULT_DOI = "10.1371/journal.pone.0000308"
DEFAULT_IDEA = "evidence provenance in reproducible research workflows"
LIVE_PROJECT_PREFIX = "live-m05-smoke"


def configured_label(value: object) -> str:
    """Return a non-sensitive configuration status label."""

    return "yes" if value else "no"


def _generated_project_id() -> str:
    timestamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return f"{LIVE_PROJECT_PREFIX}-{timestamp}-{secrets.token_hex(3)}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Opt-in live M05 OA or E2E smoke test")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument(
        "--oa-only",
        action="store_true",
        help="verify one real DOI OA-to-Reader chain",
    )
    modes.add_argument("--e2e", action="store_true", help="verify the bounded live M05 pipeline")
    parser.add_argument(
        "--doi",
        default=DEFAULT_DOI,
        help=f"DOI for --oa-only (default: known PLOS OA DOI {DEFAULT_DOI})",
    )
    parser.add_argument("--idea", default=DEFAULT_IDEA, help="research idea for --e2e")
    parser.add_argument(
        "--project-id",
        help="reuse this isolated project only when its full_text directory has no existing PDFs",
    )
    parser.add_argument(
        "--per-connector-limit",
        type=int,
        default=3,
        help="small live retrieval limit per connector and query (default: 3)",
    )
    return parser


def _ensure_project(application: AutoResearchApplication, project_id: str) -> None:
    if application.projects.get(project_id) is None:
        application.create_project(
            ProjectCreate(
                project_id=project_id,
                title="Live M05 smoke test",
                idea="Temporary isolated project for an opt-in live M05 check.",
            ),
            owner="live-smoke",
        )


def _pdf_directory(application: AutoResearchApplication, project_id: str) -> Path:
    return _pdf_directory_for_root(application.settings.projects_dir, project_id)


def _pdf_directory_for_root(projects_dir: Path, project_id: str) -> Path:
    root = Path(projects_dir).resolve()
    project_dir = (root / project_id).resolve()
    if not project_dir.is_relative_to(root):
        raise ValueError("project path escaped projects directory")
    return project_dir / "02_literature" / "full_text"


def _project_id_for_run(args: argparse.Namespace, settings: object) -> str | None:
    if not args.project_id:
        project_id = _generated_project_id()
        print(f"Generated isolated project ID: {project_id}")
        return project_id

    directory = _pdf_directory_for_root(settings.projects_dir, args.project_id)
    existing_pdfs = sorted(directory.glob("*.pdf")) if directory.is_dir() else []
    if existing_pdfs:
        print("Refusing to reuse a project ID with existing PDFs; choose a new --project-id.")
        print(f"Existing PDF directory: {directory}")
        return None
    return args.project_id


def _e2e_success(
    *,
    query_rewrite_used: bool,
    semantic_unavailable: bool,
    semantic_failure_count: int,
    reader_success_count: int,
) -> bool:
    return (
        query_rewrite_used
        and not semantic_unavailable
        and semantic_failure_count == 0
        and reader_success_count > 0
    )


def _print_pdf_directory(directory: Path) -> None:
    print(f"PDF directory: {directory}")
    files = sorted(directory.glob("*.pdf")) if directory.is_dir() else []
    if not files:
        print("Downloaded PDF files: none")
        return
    print("Downloaded PDF files:")
    for path in files:
        print(f"- {path.name} ({path.stat().st_size} bytes)")


def _oa_only(args: argparse.Namespace) -> int:
    settings = get_settings()
    if not settings.unpaywall_email:
        print("UNPAYWALL_EMAIL configured: no")
        print("Set UNPAYWALL_EMAIL in the environment before running --oa-only.")
        return 2
    print("UNPAYWALL_EMAIL configured: yes")
    project_id = _project_id_for_run(args, settings)
    if project_id is None:
        return 2

    application = AutoResearchApplication(settings.model_copy(update={"network_enabled": True}))
    try:
        _ensure_project(application, project_id)
        paper = PaperRecord(
            project_id=project_id,
            title="Live M05 OA smoke paper",
            doi=args.doi,
            source="live_smoke",
        )
        persisted, _ = application.search._persist(paper)
        oa = application.open_access.resolve(persisted)
        materialized = application.full_text.materialize(persisted, oa)
        paper = materialized.paper

        local_path = Path(paper.full_text_path) if paper.full_text_path else None
        pdf_valid = bool(local_path and application.full_text._valid_pdf(local_path))
        reader_succeeded = False
        locator_count = 0
        example_locator = "none"
        if pdf_valid:
            try:
                card, _ = application.reader.read(paper)
                reader_succeeded = True
                locator_count = len(card.locators)
                example_locator = card.locators[0] if card.locators else "none"
            except Exception as exc:
                print(f"Reader error: {type(exc).__name__}")

        print("\nOA SMOKE")
        print(f"DOI: {args.doi}")
        print(f"OA status: {oa.status.value}")
        print(f"OA provider/source: {oa.source or 'unknown'}")
        print(f"Checked providers: {', '.join(oa.checked_sources) or 'none'}")
        print(f"Full-text URL found: {configured_label(oa.fulltext_url)}")
        print(f"License: {oa.license or 'unknown'}")
        print(
            "PDF downloaded: "
            f"{configured_label(local_path and local_path.is_file() and pdf_valid)}"
        )
        print(f"Local PDF path: {local_path or 'none'}")
        print(
            "Local PDF bytes: "
            f"{local_path.stat().st_size if local_path and local_path.is_file() else 'none'}"
        )
        print(f"Reader succeeded: {configured_label(reader_succeeded)}")
        print(f"Reader locator count: {locator_count}")
        print(f"Example locator: {example_locator}")
        if oa.diagnostics or materialized.diagnostics:
            print("Diagnostics:")
            for diagnostic in [*oa.diagnostics, *materialized.diagnostics][:8]:
                print(f"- {diagnostic[:240]}")
        _print_pdf_directory(_pdf_directory(application, project_id))

        url_is_http = bool(
            oa.fulltext_url
            and urlsplit(oa.fulltext_url).scheme in {"http", "https"}
        )
        success = (
            oa.status is OpenAccessStatus.OPEN_ACCESS
            and url_is_http
            and pdf_valid
            and local_path is not None
            and local_path.is_file()
            and local_path.stat().st_size > 0
            and reader_succeeded
        )
        return 0 if success else 1
    finally:
        application.close()


def _e2e(args: argparse.Namespace) -> int:
    settings = get_settings()
    if not settings.llm_configured:
        print("LLM configured: no")
        print("Configure LLM_PROVIDER, LLM_API_KEY, LLM_BASE_URL, and LLM_MODEL before --e2e.")
        return 2
    if args.per_connector_limit < 1:
        print("--per-connector-limit must be at least 1.")
        return 2
    project_id = _project_id_for_run(args, settings)
    if project_id is None:
        return 2

    print("LLM configured: yes")
    application = AutoResearchApplication(settings.model_copy(update={"network_enabled": True}))
    try:
        _ensure_project(application, project_id)
        before_ids = {
            paper["paper_id"]
            for paper in application.store.list("paper", project_id=project_id)
        }
        state = ResearchState(
            project_id=project_id,
            idea=args.idea,
            run_status=RunStatus.RUNNING,
        )
        scoped = application.orchestrator_agent.scope(state.model_dump(mode="json"))
        queries = scoped["search_queries"]
        rewrite_fallback = any(
            "query rewriting unavailable" in diagnostic
            or "query rewriting returned invalid" in diagnostic
            for diagnostic in scoped.get("diagnostics", [])
        )
        if len(queries) != 3 or rewrite_fallback:
            print("LLM query rewrite did not complete with three valid live queries.")
            return 1
        print("LLM query rewrite used: yes")
        outcome = application.search.search(
            project_id,
            queries,
            per_connector_limit=args.per_connector_limit,
            relevance_context=args.idea,
        )
        after_ids = {
            paper["paper_id"]
            for paper in application.store.list("paper", project_id=project_id)
        }
        observed_count = len(after_ids - before_ids)
        events = application.store.events(project_id)
        event = next(
            item["payload"]
            for item in reversed(events)
            if item["event_type"] == "papers.search_completed"
        )
        workset_ids = event.get("reader_workset_paper_ids", event.get("paper_ids", []))
        deferred_ids = event.get("deferred_paper_ids", [])
        semantic_failures = [
            diagnostic
            for diagnostic in outcome.diagnostics
            if "LLM semantic screening failed for batch" in diagnostic
        ]
        semantic_unavailable = any(
            "semantic relevance screening unavailable" in diagnostic
            for diagnostic in outcome.diagnostics
        )

        reader_successes: list[tuple[PaperRecord, int, str]] = []
        reader_failures = 0
        for paper in outcome.papers:
            try:
                card, _ = application.reader.read(paper)
                if paper.full_text_path and Path(paper.full_text_path).is_file():
                    reader_successes.append(
                        (
                            paper,
                            len(card.locators),
                            card.locators[0] if card.locators else "none",
                        )
                    )
            except Exception:
                reader_failures += 1

        oa_records = [
            application.store.get(OPEN_ACCESS_RECORD_KIND, paper_id)
            for paper_id in workset_ids
        ]
        oa_records = [record for record in oa_records if record]
        oa_open = sum(
            record["status"] == OpenAccessStatus.OPEN_ACCESS.value for record in oa_records
        )
        oa_no_fulltext = sum(record["status"] == "no_open_fulltext_found" for record in oa_records)
        oa_unknown = sum(
            record["status"] == OpenAccessStatus.UNKNOWN.value for record in oa_records
        )
        downloaded = [
            paper
            for paper in outcome.papers
            if paper.full_text_path and Path(paper.full_text_path).is_file()
        ]
        print("\nM05 LIVE E2E")
        print(f"Original idea:\n{args.idea}")
        print("Rewritten queries:")
        for index, query in enumerate(queries, start=1):
            print(f"{index}. {query}")
        print("Retrieval:")
        print(f"Raw/observed candidates: {observed_count}")
        print(f"Reader workset: {len(workset_ids)}")
        print(f"Deferred candidates: {len(deferred_ids)}")
        print(f"LLM semantic screening used: {configured_label(not semantic_unavailable)}")
        print(f"LLM semantic screening batch failures: {len(semantic_failures)}")
        print("Reader workset papers:")
        for paper in outcome.papers:
            print(f"[selected] {paper.title}")
        print(
            "Semantic score labels: unavailable from the current production outcome; "
            "no scores were fabricated."
        )
        print("OA:")
        print(f"OA open: {oa_open}")
        print(f"No OA full text found: {oa_no_fulltext}")
        print(f"OA unknown: {oa_unknown}")
        print("PDF:")
        print(f"Downloaded PDFs: {len(downloaded)}")
        download_failures = sum(
            "materialization failed" in diagnostic
            for diagnostic in outcome.diagnostics
        )
        print(f"Download failures: {download_failures}")
        print(f"Reader locally readable papers: {len(reader_successes)}")
        print(f"Reader failures: {reader_failures}")
        print("Downloaded files:")
        for paper in downloaded:
            print(f"- {paper.full_text_path}")
        _print_pdf_directory(_pdf_directory(application, project_id))

        success = _e2e_success(
            query_rewrite_used=True,
            semantic_unavailable=semantic_unavailable,
            semantic_failure_count=len(semantic_failures),
            reader_success_count=len(reader_successes),
        )
        print(f"\nFull search-to-Reader chain completed: {configured_label(success)}")
        return 0 if success else 1
    finally:
        application.close()


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _oa_only(args) if args.oa_only else _e2e(args)
    except Exception as exc:
        print(f"Smoke test failed: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
