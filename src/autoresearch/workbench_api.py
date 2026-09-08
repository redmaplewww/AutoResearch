from __future__ import annotations

import json
from typing import Annotated

from fastapi import FastAPI, File, Form, Header, Query, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse

from autoresearch.application import AutoResearchApplication
from autoresearch.workbench_contracts import (
    DomainAnalysisCreate,
    FindingResolution,
    IdeaMessageCreate,
    ManuscriptCreate,
    ManuscriptRevisionCreate,
    PaperImport,
    PlaybookCreate,
    ProjectV2Create,
    ProjectV2Update,
    ReadingCardCreate,
    ReportApproval,
    ReportCreate,
    ResearchBriefCreate,
    ReviewCreate,
    ScientificReviewCreate,
    SearchCreate,
    SynthesisCreate,
)
from autoresearch.workbench_service import WorkbenchError

IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key")]


def register_workbench_api(app: FastAPI, runtime: AutoResearchApplication) -> None:
    @app.exception_handler(WorkbenchError)
    async def workbench_error_handler(_request, exc: WorkbenchError):
        return JSONResponse(status_code=exc.status_code, content=exc.payload())

    @app.get("/api/v1/capabilities")
    def capabilities():
        return runtime.workbench.capabilities()

    @app.get("/api/v1/projects")
    def list_projects():
        return runtime.workbench.list_projects()

    @app.post("/api/v1/projects", status_code=201)
    def create_project(request: ProjectV2Create, idempotency_key: IdempotencyKey = None):
        return runtime.workbench.create_project(
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}")
    def get_project(project_id: str):
        return runtime.workbench.get_project(project_id)

    @app.patch("/api/v1/projects/{project_id}")
    def update_project(project_id: str, request: ProjectV2Update):
        return runtime.workbench.update_project(project_id, request)

    @app.get("/api/v1/projects/{project_id}/idea/messages")
    def list_idea_messages(project_id: str):
        return runtime.workbench.list_idea_messages(project_id)

    @app.post("/api/v1/projects/{project_id}/idea/messages", status_code=201)
    def add_idea_message(
        project_id: str,
        request: IdeaMessageCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.add_idea_message(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/briefs")
    def list_briefs(project_id: str):
        return runtime.workbench.list_briefs(project_id)

    @app.post("/api/v1/projects/{project_id}/briefs", status_code=201)
    def create_brief(
        project_id: str,
        request: ResearchBriefCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.create_brief(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/searches")
    def list_searches(project_id: str):
        return runtime.workbench.list_searches(project_id)

    @app.post("/api/v1/projects/{project_id}/searches", status_code=201)
    def start_search(
        project_id: str,
        request: SearchCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.start_search(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/papers")
    def list_papers(project_id: str):
        return runtime.workbench.list_papers(project_id)

    @app.post("/api/v1/projects/{project_id}/papers", status_code=201)
    def import_paper(
        project_id: str,
        request: PaperImport,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.import_paper(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.post("/api/v1/projects/{project_id}/documents", status_code=201)
    async def import_document(
        project_id: str,
        file: Annotated[UploadFile, File()],
        license_name: Annotated[str, Form()] = "user_authorized",
        paper_id: Annotated[str | None, Form()] = None,
    ):
        return runtime.workbench.import_document(
            project_id,
            filename=file.filename or "document",
            content=await file.read(),
            license_name=license_name,
            paper_id=paper_id,
        )

    @app.get("/api/v1/projects/{project_id}/reading-cards")
    def list_reading_cards(project_id: str):
        return runtime.workbench.list_reading_cards(project_id)

    @app.post("/api/v1/projects/{project_id}/reading-cards", status_code=201)
    def create_reading_card(
        project_id: str,
        request: ReadingCardCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.create_reading_card(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/syntheses")
    def list_syntheses(project_id: str):
        return runtime.workbench.list_syntheses(project_id)

    @app.get("/api/v1/projects/{project_id}/domain/analyses")
    def list_domain_analyses(project_id: str):
        return runtime.domain.list_analyses(project_id)

    @app.post("/api/v1/projects/{project_id}/domain/analyses", status_code=201)
    def create_domain_analyses(
        project_id: str,
        request: DomainAnalysisCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.domain.analyze_papers(
            project_id,
            request.paper_ids,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/domain/playbook")
    def get_domain_playbook(project_id: str):
        return runtime.domain.latest_playbook(project_id)

    @app.post("/api/v1/projects/{project_id}/domain/playbook", status_code=201)
    def create_domain_playbook(
        project_id: str,
        request: PlaybookCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.domain.create_playbook(
            project_id,
            request.title,
            idempotency_key=idempotency_key,
        )

    @app.post("/api/v1/projects/{project_id}/syntheses", status_code=201)
    def create_synthesis(
        project_id: str,
        request: SynthesisCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.create_synthesis(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/reports")
    def list_reports(project_id: str):
        return runtime.workbench.list_reports(project_id)

    @app.post("/api/v1/projects/{project_id}/reports", status_code=201)
    def create_report(
        project_id: str,
        request: ReportCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.create_report(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.post("/api/v1/reports/{report_id}/approve")
    def approve_report(report_id: str, request: ReportApproval):
        return runtime.workbench.approve_report(report_id, request)

    @app.get("/api/v1/projects/{project_id}/manuscripts")
    def list_manuscripts(project_id: str):
        return runtime.workbench.list_manuscripts(project_id)

    @app.post("/api/v1/projects/{project_id}/manuscripts", status_code=201)
    def create_manuscript(
        project_id: str,
        request: ManuscriptCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.create_manuscript(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.post("/api/v1/manuscripts/{manuscript_id}/versions", status_code=201)
    def revise_manuscript(
        manuscript_id: str,
        request: ManuscriptRevisionCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.revise_manuscript(
            manuscript_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.post("/api/v1/manuscripts/{manuscript_id}/approve")
    def approve_manuscript(manuscript_id: str, request: ReportApproval):
        return runtime.workbench.approve_manuscript(manuscript_id, request)

    @app.get("/api/v1/projects/{project_id}/reviews")
    def list_reviews(project_id: str):
        return runtime.workbench.list_reviews(project_id)

    @app.post("/api/v1/projects/{project_id}/reviews", status_code=201)
    def create_review(
        project_id: str,
        request: ReviewCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.create_review(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/review-runs")
    def list_scientific_reviews(project_id: str):
        return runtime.workbench.list_scientific_reviews(project_id)

    @app.post("/api/v1/projects/{project_id}/review-runs", status_code=201)
    def create_scientific_review(
        project_id: str,
        request: ScientificReviewCreate,
        idempotency_key: IdempotencyKey = None,
    ):
        return runtime.workbench.create_scientific_review(
            project_id,
            request,
            idempotency_key=idempotency_key,
        )

    @app.get("/api/v1/projects/{project_id}/review-runs/{review_run_id}")
    def get_scientific_review(project_id: str, review_run_id: str):
        return runtime.workbench.get_scientific_review(project_id, review_run_id)

    @app.get(
        "/api/v1/projects/{project_id}/review-runs/{review_run_id}/artifacts/{key}"
    )
    def get_scientific_review_artifact(
        project_id: str,
        review_run_id: str,
        key: str,
    ):
        return runtime.workbench.scientific_review_artifact(
            project_id,
            review_run_id,
            key,
        )

    @app.patch("/api/v1/reviews/{review_id}/findings")
    def resolve_finding(review_id: str, request: FindingResolution):
        return runtime.workbench.resolve_finding(review_id, request)

    @app.get("/api/v1/projects/{project_id}/evidence")
    def list_evidence(project_id: str):
        return runtime.workbench.list_evidence(project_id)

    @app.get("/api/v1/projects/{project_id}/knowledge")
    def knowledge(project_id: str, q: str = Query(default="", max_length=500)):
        return runtime.workbench.knowledge_search(project_id, q)

    @app.get("/api/v1/projects/{project_id}/files")
    def list_files(project_id: str):
        return runtime.workbench.list_files(project_id)

    @app.get("/api/v1/projects/{project_id}/runs")
    def list_runs(project_id: str):
        return runtime.workbench.list_runs(project_id)

    @app.get("/api/v1/runs/{run_id}/events")
    def run_events(run_id: str):
        events = runtime.workbench.run_events(run_id)

        def stream():
            for event in events:
                yield f"id: {event['sequence']}\nevent: {event['event_type']}\n"
                yield f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    @app.post("/api/v1/runs/{run_id}/resume")
    def resume_run(run_id: str):
        return runtime.workbench.resume_run(run_id)

    @app.post("/api/v1/runs/{run_id}/cancel")
    def cancel_run(run_id: str):
        return runtime.workbench.cancel_run(run_id)
