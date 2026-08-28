from __future__ import annotations

import hashlib
import io
import json
import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from autoresearch.contracts import (
    EvidenceGrade,
    EvidenceItem,
    EvidenceType,
    PaperRecord,
    ReadingCard,
    ReviewRunRecord,
    ReviewRunRequest,
    new_id,
    utc_now,
)
from autoresearch.workbench_contracts import (
    ArtifactStatus,
    CapabilityState,
    CapabilityStatus,
    FindingResolution,
    IdeaMessage,
    IdeaMessageCreate,
    ManuscriptCreate,
    ManuscriptRevisionCreate,
    PaperImport,
    ProjectV2Create,
    ProjectV2Update,
    ReadingCardCreate,
    ReportApproval,
    ReportCreate,
    ResearchBrief,
    ResearchBriefCreate,
    ReviewCreate,
    RunEvent,
    ScientificReviewArtifact,
    ScientificReviewCreate,
    SearchCreate,
    SynthesisCreate,
    TaskStatus,
    WorkbenchRun,
)


class WorkbenchError(RuntimeError):
    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        retryable: bool = False,
        resolution: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.resolution = resolution
        self.details = details or {}

    def payload(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "resolution": self.resolution,
            "details": self.details,
        }


class WorkbenchService:
    def __init__(self, application: Any):
        self.application = application
        self.store = application.store
        self.settings = application.settings
        self.projects = application.projects
        self.evidence = application.evidence

    @property
    def llm(self):
        """Resolve the active managed client instead of caching a stale test/profile client."""
        return self.application.llm

    def _project(self, project_id: str) -> dict[str, Any]:
        project = self.store.get("project", project_id)
        if project is None:
            raise WorkbenchError(
                status_code=404,
                code="project_not_found",
                message="研究项目不存在。",
                resolution="返回项目中心并选择一个现有项目。",
            )
        return project

    def _idempotent(
        self,
        scope: str,
        key: str | None,
        operation: Any,
    ) -> dict[str, Any]:
        if key:
            existing = self.store.get_idempotent(scope, key)
            if existing is not None:
                return existing
        result = operation()
        if key:
            self.store.remember_idempotent(scope, key, result)
        return result

    def list_projects(self) -> list[dict[str, Any]]:
        projects = self.store.list("project", partition="projects")
        return sorted(projects, key=lambda item: item.get("project_id", ""))

    def create_project(
        self,
        request: ProjectV2Create,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        def create() -> dict[str, Any]:
            from autoresearch.contracts import ProjectCreate

            self.application.create_project(
                ProjectCreate(
                    project_id=request.project_id,
                    title=request.title,
                    idea=request.description,
                )
            )
            record = {
                "project_id": request.project_id,
                "title": request.title,
                "description": request.description,
                "idea": request.description,
                "target_output": request.target_output,
                "profile": request.profile,
                "status": "active",
                "created_at": utc_now().isoformat(),
            }
            self.store.put(
                "project",
                request.project_id,
                record,
                project_id=request.project_id,
                partition="projects",
            )
            return record

        try:
            return self._idempotent(
                f"v2:create-project:{request.project_id}",
                idempotency_key,
                create,
            )
        except FileExistsError as exc:
            raise WorkbenchError(
                status_code=409,
                code="project_exists",
                message="项目标识已存在，系统没有覆盖原项目。",
                resolution="换一个项目标识，或从项目中心打开已有项目。",
            ) from exc

    def get_project(self, project_id: str) -> dict[str, Any]:
        return self._project(project_id)

    def update_project(self, project_id: str, request: ProjectV2Update) -> dict[str, Any]:
        current = self._project(project_id)
        changes = request.model_dump(exclude_none=True)
        updated = {**current, **changes, "updated_at": utc_now().isoformat()}
        self.store.put(
            "project",
            project_id,
            updated,
            project_id=project_id,
            partition="projects",
        )
        self.store.append_event(
            "project.updated",
            {"changes": sorted(changes)},
            project_id=project_id,
            actor="user",
        )
        return updated

    def capabilities(self) -> list[CapabilityStatus]:
        llm_configured = bool(self.llm.available)
        network_configured = bool(self.settings.network_enabled)
        review_backend = self.application.review_workflow.safe_status()
        return [
            CapabilityStatus(
                capability="llm",
                state=(
                    CapabilityState.CONFIGURED if llm_configured else CapabilityState.UNAVAILABLE
                ),
                configured=llm_configured,
                available=None if llm_configured else False,
                reason=(
                    "模型配置已存在；需通过一次真实任务或显式检查确认可用性。"
                    if llm_configured
                    else "未配置受管模型；生成型功能保持禁用。"
                ),
                resolution=None if llm_configured else "使用本机受管配置工具注入模型配置。",
            ),
            CapabilityStatus(
                capability="network_search",
                state=(
                    CapabilityState.CONFIGURED
                    if network_configured
                    else CapabilityState.UNAVAILABLE
                ),
                configured=network_configured,
                available=None if network_configured else False,
                reason=(
                    "网络检索已启用；每次检索仍会记录连接器实际结果。"
                    if network_configured
                    else "网络检索关闭；仍可导入 DOI 元数据和本地授权文件。"
                ),
                resolution=None if network_configured else "启用受控网络检索后重新检查。",
            ),
            CapabilityStatus(
                capability="database",
                state=CapabilityState.AVAILABLE,
                configured=True,
                available=True,
                reason="SQLite canonical store 可写。",
            ),
            CapabilityStatus(
                capability="project_files",
                state=CapabilityState.AVAILABLE,
                configured=True,
                available=True,
                reason="受控项目目录可用。",
            ),
            CapabilityStatus(
                capability="scientific_review",
                state=(
                    CapabilityState.CONFIGURED
                    if llm_configured and review_backend.get("health") != "unavailable"
                    else CapabilityState.UNAVAILABLE
                ),
                configured=llm_configured,
                available=(
                    None
                    if llm_configured and review_backend.get("health") != "unavailable"
                    else False
                ),
                reason=(
                    "Scientific-review Writer 入口已配置；真实可用性由每次运行回执确认。"
                    if llm_configured and review_backend.get("health") != "unavailable"
                    else "Scientific-review 需要受管模型和可用的写作服务。"
                ),
                resolution=(
                    None
                    if llm_configured and review_backend.get("health") != "unavailable"
                    else "检查受管模型配置和 scientific-review 服务健康状态。"
                ),
            ),
        ]

    def create_scientific_review(
        self,
        project_id: str,
        request: ScientificReviewCreate,
        *,
        idempotency_key: str | None,
    ) -> ReviewRunRecord:
        self._project(project_id)
        self._require_llm()
        if not idempotency_key or len(idempotency_key) < 8:
            raise WorkbenchError(
                status_code=422,
                code="idempotency_key_required",
                message="启动综述需要有效的幂等键。",
                resolution="由前端重新提交；不要重复点击生成按钮。",
            )
        project_dir = self.projects.project_path(project_id)
        corpus_path = (project_dir / request.corpus_relative_path).resolve()
        if not corpus_path.is_relative_to(project_dir) or not corpus_path.is_file():
            raise WorkbenchError(
                status_code=409,
                code="review_corpus_missing",
                message="项目中没有可用的综述语料。",
                resolution=(
                    "先在论文搜集与阅读流程建立 02_literature/REVIEW_CORPUS.json，"
                    "或填写项目内已有语料的相对路径。"
                ),
            )
        try:
            return self.application.run_scientific_review(
                ReviewRunRequest(
                    project_id=project_id,
                    idempotency_key=idempotency_key,
                    **request.model_dump(),
                )
            )
        except ValueError as exc:
            raise WorkbenchError(
                status_code=409,
                code="scientific_review_conflict",
                message=str(exc),
                resolution="检查运行模式、项目内相对路径和幂等键后重试。",
            ) from exc

    def list_scientific_reviews(self, project_id: str) -> list[ReviewRunRecord]:
        self._project(project_id)
        return self.application.list_review_runs(project_id)

    def get_scientific_review(
        self,
        project_id: str,
        review_run_id: str,
    ) -> ReviewRunRecord:
        self._project(project_id)
        record = self.application.get_review_run(review_run_id)
        if record is None or record.project_id != project_id:
            raise WorkbenchError(
                status_code=404,
                code="scientific_review_not_found",
                message="当前项目中没有该综述运行。",
                resolution="刷新运行列表并重新选择。",
            )
        return record

    def scientific_review_artifact(
        self,
        project_id: str,
        review_run_id: str,
        key: str,
    ) -> ScientificReviewArtifact:
        record = self.get_scientific_review(project_id, review_run_id)
        relative_path = record.artifacts.get(key)
        if not relative_path:
            raise WorkbenchError(
                status_code=404,
                code="scientific_review_artifact_not_found",
                message="该运行没有请求的产物。",
                resolution="选择运行回执中已经列出的稿件、情境或质检产物。",
            )
        project_dir = self.projects.project_path(project_id)
        target = (project_dir / relative_path).resolve()
        allowed_suffixes = {".md", ".json", ".txt", ".yaml", ".yml"}
        if (
            not target.is_relative_to(project_dir)
            or target.suffix.lower() not in allowed_suffixes
            or not target.is_file()
        ):
            raise WorkbenchError(
                status_code=404,
                code="scientific_review_artifact_unavailable",
                message="综述产物不在当前后端可读取的项目目录中。",
                resolution="检查独立服务是否与主后端共享同一项目目录。",
            )
        if target.stat().st_size > 5 * 1024 * 1024:
            raise WorkbenchError(
                status_code=413,
                code="scientific_review_artifact_too_large",
                message="综述产物超过前端预览限制。",
                resolution="通过项目文件目录审阅该产物。",
            )
        return ScientificReviewArtifact(
            review_run_id=review_run_id,
            key=key,
            relative_path=relative_path,
            media_type="application/json" if target.suffix.lower() == ".json" else "text/markdown",
            content=target.read_text(encoding="utf-8"),
        )

    def _require_llm(self) -> None:
        if not self.llm.available:
            raise WorkbenchError(
                status_code=503,
                code="capability_unavailable",
                message="该操作需要已配置的研究模型；系统没有生成模板替代品。",
                retryable=True,
                resolution="在研究设置中配置模型，然后重新执行。",
            )

    def _run(
        self,
        project_id: str,
        task_type: str,
        request_payload: dict[str, Any] | None = None,
        retry_of: str | None = None,
    ) -> WorkbenchRun:
        run = WorkbenchRun(
            project_id=project_id,
            task_type=task_type,
            request_payload=request_payload or {},
            retry_of=retry_of,
        )
        self.store.put(
            "workbench_run",
            run.run_id,
            run,
            project_id=project_id,
            partition="runs",
        )
        self._event(run, "run.started", f"{task_type} 已启动")
        return run

    def _event(
        self,
        run: WorkbenchRun,
        event_type: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> RunEvent:
        events = self.store.list("run_event", project_id=run.project_id)
        sequence = 1 + sum(1 for event in events if event["run_id"] == run.run_id)
        event = RunEvent(
            run_id=run.run_id,
            project_id=run.project_id,
            sequence=sequence,
            event_type=event_type,
            summary=summary,
            metadata=metadata or {},
        )
        self.store.put(
            "run_event",
            event.event_id,
            event,
            project_id=run.project_id,
            partition="runs",
        )
        return event

    def _finish_run(
        self,
        run: WorkbenchRun,
        *,
        status: TaskStatus,
        result_ref: str | None = None,
        blocker: str | None = None,
    ) -> WorkbenchRun:
        updated = run.model_copy(
            update={
                "status": status,
                "result_ref": result_ref,
                "blocker": blocker,
                "updated_at": utc_now(),
            }
        )
        self.store.put(
            "workbench_run",
            updated.run_id,
            updated,
            project_id=updated.project_id,
            partition="runs",
        )
        self._event(
            updated,
            f"run.{status.value}",
            blocker or f"{updated.task_type} {status.value}",
            {"result_ref": result_ref},
        )
        return updated

    @staticmethod
    def _string_list(value: Any, *, limit: int = 20) -> list[str]:
        if isinstance(value, str):
            item = value.strip()
            return [item[:1000]] if item else []
        if not isinstance(value, list):
            return []
        return [str(item).strip()[:1000] for item in value if str(item).strip()][:limit]

    def list_idea_messages(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("idea_message", project_id=project_id)

    def add_idea_message(
        self,
        project_id: str,
        request: IdeaMessageCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)

        def create() -> dict[str, Any]:
            user_message = IdeaMessage(
                project_id=project_id,
                role="user",
                content=request.content,
            )
            self.store.put(
                "idea_message",
                user_message.message_id,
                user_message,
                project_id=project_id,
                partition="projects",
            )
            result: dict[str, Any] = {"user_message": user_message.model_dump(mode="json")}
            if not request.request_reply:
                return result
            self._require_llm()
            run = self._run(
                project_id,
                "idea_dialogue",
                {"content": request.content, "request_reply": True},
            )
            try:
                history = self.list_idea_messages(project_id)[-12:]
                response = self.llm.complete_json(
                    system=(
                        "You are the AutoResearch orchestrator. Clarify a research idea without "
                        "claiming novelty or results. Return JSON with reply, questions, "
                        "assumptions, and stop_conditions. Keep unknowns explicit and ask only "
                        "material questions."
                    ),
                    user=json.dumps(history, ensure_ascii=False, default=str),
                )
                if not isinstance(response, dict) or not str(response.get("reply", "")).strip():
                    raise ValueError("model reply did not satisfy the idea dialogue schema")
                assistant = IdeaMessage(
                    project_id=project_id,
                    role="assistant",
                    content=str(response["reply"]).strip()[:5000],
                    metadata={
                        "questions": self._string_list(response.get("questions"), limit=5),
                        "assumptions": self._string_list(response.get("assumptions"), limit=10),
                        "stop_conditions": self._string_list(
                            response.get("stop_conditions"), limit=10
                        ),
                        "model": self.settings.llm_model,
                    },
                )
                self.store.put(
                    "idea_message",
                    assistant.message_id,
                    assistant,
                    project_id=project_id,
                    partition="projects",
                )
                self._finish_run(
                    run,
                    status=TaskStatus.COMPLETED,
                    result_ref=assistant.message_id,
                )
                result["assistant_message"] = assistant.model_dump(mode="json")
                result["run_id"] = run.run_id
                return result
            except WorkbenchError:
                raise
            except Exception as exc:
                self._finish_run(
                    run,
                    status=TaskStatus.BLOCKED,
                    blocker=f"模型响应不可用：{type(exc).__name__}",
                )
                raise WorkbenchError(
                    status_code=502,
                    code="model_response_invalid",
                    message="研究助手没有返回可验证的结构化回复。",
                    retryable=True,
                    resolution="检查模型连接后重试；已保存用户消息。",
                    details={"run_id": run.run_id, "error_type": type(exc).__name__},
                ) from exc

        return self._idempotent(
            f"v2:idea-message:{project_id}",
            idempotency_key,
            create,
        )

    def list_briefs(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("research_brief_v2", project_id=project_id)

    def create_brief(
        self,
        project_id: str,
        request: ResearchBriefCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)

        def create() -> dict[str, Any]:
            current = self.list_briefs(project_id)
            brief = ResearchBrief(
                project_id=project_id,
                version=len(current) + 1,
                **request.model_dump(),
            )
            self.store.put(
                "research_brief_v2",
                brief.brief_id,
                brief,
                project_id=project_id,
                partition="projects",
            )
            return brief.model_dump(mode="json")

        return self._idempotent(f"v2:brief:{project_id}", idempotency_key, create)

    def list_papers(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("paper", project_id=project_id)

    def list_searches(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("search_session_v2", project_id=project_id)

    def start_search(
        self,
        project_id: str,
        request: SearchCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)
        if not self.settings.network_enabled:
            raise WorkbenchError(
                status_code=503,
                code="network_search_unavailable",
                message="网络检索未启用；系统没有生成虚拟搜索结果。",
                retryable=True,
                resolution="启用受控网络检索，或导入 DOI/本地授权文件。",
            )

        def create() -> dict[str, Any]:
            run = self._run(project_id, "literature_search", request.model_dump(mode="json"))
            try:
                outcome = self.application.search.search(project_id, request.queries)
                item = {
                    "search_id": new_id("search"),
                    "project_id": project_id,
                    "queries": request.queries,
                    "paper_ids": [paper.paper_id for paper in outcome.papers],
                    "diagnostics": outcome.diagnostics,
                    "status": (
                        TaskStatus.COMPLETED.value if outcome.papers else TaskStatus.BLOCKED.value
                    ),
                    "created_at": utc_now().isoformat(),
                }
                self.store.put(
                    "search_session_v2",
                    item["search_id"],
                    item,
                    project_id=project_id,
                    partition="papers",
                )
                self._finish_run(
                    run,
                    status=(TaskStatus.COMPLETED if outcome.papers else TaskStatus.BLOCKED),
                    result_ref=item["search_id"],
                    blocker=None if outcome.papers else "检索没有返回真实论文记录。",
                )
                return item
            except Exception as exc:
                self._finish_run(
                    run,
                    status=TaskStatus.BLOCKED,
                    blocker=f"检索失败：{type(exc).__name__}",
                )
                raise WorkbenchError(
                    status_code=502,
                    code="search_failed",
                    message="真实论文检索失败，未生成替代记录。",
                    retryable=True,
                    resolution="检查网络与连接器后重试，或改用本地导入。",
                    details={"run_id": run.run_id, "error_type": type(exc).__name__},
                ) from exc

        return self._idempotent(f"v2:search:{project_id}", idempotency_key, create)

    def import_paper(
        self,
        project_id: str,
        request: PaperImport,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)

        def create() -> dict[str, Any]:
            paper = PaperRecord(
                project_id=project_id,
                title=request.title,
                abstract=request.abstract,
                authors=request.authors,
                year=request.year,
                doi=request.doi,
                url=request.url,
                source=request.source,
                source_record_id=request.doi or request.url or new_id("user_source"),
            )
            self.store.put(
                "paper",
                paper.paper_id,
                {
                    **paper.model_dump(mode="json"),
                    "license": request.license,
                    "document_status": "metadata_only",
                },
                project_id=project_id,
                partition="papers",
            )
            evidence = self.evidence.add(
                EvidenceItem(
                    project_id=project_id,
                    evidence_type=EvidenceType.PAPER,
                    grade=EvidenceGrade.E1,
                    title=f"Imported scholarly metadata: {paper.title}",
                    claim="The user imported this bibliographic record for screening.",
                    source_uri=paper.url,
                    source_id=paper.paper_id,
                    locator="bibliographic metadata",
                    independent_source=paper.doi
                    or paper.url
                    or paper.source_record_id
                    or paper.paper_id,
                    metadata={"license": request.license},
                ),
                actor="user",
            )
            return {
                **paper.model_dump(mode="json"),
                "license": request.license,
                "evidence_ids": [evidence.evidence_id],
            }

        return self._idempotent(f"v2:paper:{project_id}", idempotency_key, create)

    def list_reading_cards(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("reading_card", project_id=project_id)

    def create_reading_card(
        self,
        project_id: str,
        request: ReadingCardCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)
        self._require_llm()
        raw = self.store.get("paper", request.paper_id)
        if raw is None or raw.get("project_id") != project_id:
            raise WorkbenchError(
                status_code=404,
                code="paper_not_found",
                message="论文不在当前项目中。",
            )

        def create() -> dict[str, Any]:
            run = self._run(project_id, "reading_card", request.model_dump(mode="json"))
            try:
                source_text = str(raw.get("abstract", "")).strip()
                locator = "abstract"
                full_path = raw.get("full_text_path")
                if full_path:
                    path = Path(str(full_path)).resolve()
                    project_root = self.projects.project_path(project_id)
                    if path.is_file() and path.is_relative_to(project_root):
                        source_text = path.read_text(encoding="utf-8", errors="replace")[:80000]
                        locator = "local full text"
                if not source_text:
                    raise ValueError("paper has no readable text")
                response = self.llm.complete_json(
                    system=(
                        "Extract a reading card only from the supplied paper text. Return exactly "
                        "one JSON object with this shape: {\"method\": \"...\", \"setting\": "
                        "\"...\", \"findings\": [\"...\"], \"limitations\": [\"...\"], "
                        "\"quoted_support\": [\"...\"], \"locators\": [\"p.1\"]}. findings, "
                        "limitations, quoted_support, and locators must always be JSON arrays, "
                        "even when they contain one item. When the text contains [Page N] markers, "
                        "every finding must be supported by one or more locators using the exact "
                        "p.N form. Do not use outside knowledge. If a scalar field is absent, use "
                        "an explicit unknown string; if a list field is absent, use an empty array."
                    ),
                    user=(
                        f"Research question: {request.research_question}\n"
                        f"Paper title: {raw['title']}\nText:\n{source_text}"
                    ),
                )
                if not isinstance(response, dict):
                    raise ValueError("reading response was not an object")
                findings = self._string_list(response.get("findings"), limit=8)
                if not findings:
                    raise ValueError("reading response had no findings")
                locators = [locator]
                if full_path:
                    available_pages = {
                        int(value) for value in re.findall(r"\[Page\s+(\d+)\]", source_text)
                    }
                    if available_pages:
                        requested_pages: list[int] = []
                        for value in self._string_list(response.get("locators"), limit=20):
                            match = re.search(r"(?:p\.?|page\s*)(\d+)", value, flags=re.I)
                            if match and int(match.group(1)) in available_pages:
                                requested_pages.append(int(match.group(1)))
                        requested_pages = list(dict.fromkeys(requested_pages))
                        if not requested_pages:
                            raise ValueError("reading response had no valid page locator")
                        locators = [f"p.{page}" for page in requested_pages]
                evidence = self.evidence.add(
                    EvidenceItem(
                        project_id=project_id,
                        evidence_type=EvidenceType.PAPER,
                        grade=EvidenceGrade.E2 if full_path else EvidenceGrade.E1,
                        title=f"Reading extraction: {raw['title']}",
                        claim=findings[0],
                        source_uri=raw.get("url") or full_path,
                        source_id=request.paper_id,
                        locator=", ".join(locators),
                        checksum=raw.get("full_text_checksum"),
                        independent_source=raw.get("doi") or raw.get("url") or request.paper_id,
                        metadata={
                            "model": self.settings.llm_model,
                            "full_text_used": bool(full_path),
                            "document_id": raw.get("document_id"),
                        },
                    ),
                    actor="paper_reader",
                )
                card = ReadingCard(
                    project_id=project_id,
                    paper_id=request.paper_id,
                    research_question=request.research_question,
                    method=str(response.get("method", "unknown"))[:2000],
                    data_or_setting=str(response.get("setting", "unknown"))[:2000],
                    findings=findings,
                    limitations=self._string_list(response.get("limitations"), limit=8)
                    or ["No explicit limitation was locatable."],
                    locators=locators,
                    evidence_ids=[evidence.evidence_id],
                    confidence=0.75 if full_path else 0.5,
                )
                self.store.put(
                    "reading_card",
                    card.card_id,
                    card,
                    project_id=project_id,
                    partition="papers",
                )
                self._finish_run(run, status=TaskStatus.COMPLETED, result_ref=card.card_id)
                return card.model_dump(mode="json")
            except Exception as exc:
                self._finish_run(
                    run,
                    status=TaskStatus.BLOCKED,
                    blocker=f"阅读卡生成失败：{type(exc).__name__}",
                )
                if isinstance(exc, WorkbenchError):
                    raise
                raise WorkbenchError(
                    status_code=422,
                    code="reading_card_invalid",
                    message="没有生成可定位、可验证的阅读卡。",
                    retryable=True,
                    resolution=(
                        "模型结构化输出未通过校验，请重试；只有论文没有摘要或可读文本时，"
                        "才需要补充授权全文。"
                    ),
                    details={"run_id": run.run_id, "error_type": type(exc).__name__},
                ) from exc

        return self._idempotent(f"v2:reading:{project_id}", idempotency_key, create)

    def list_syntheses(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("synthesis_v2", project_id=project_id)

    def create_synthesis(
        self,
        project_id: str,
        request: SynthesisCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)
        self._require_llm()
        cards = [self.store.get("reading_card", card_id) for card_id in request.reading_card_ids]
        if any(card is None or card.get("project_id") != project_id for card in cards):
            raise WorkbenchError(
                status_code=422,
                code="invalid_reading_cards",
                message="综合请求包含不存在或跨项目的阅读卡。",
            )

        def create() -> dict[str, Any]:
            run = self._run(project_id, "synthesis", request.model_dump(mode="json"))
            try:
                response = self.llm.complete_json(
                    system=(
                        "Synthesize only the supplied reading cards. Return exactly one JSON "
                        "object with this shape: {\"themes\": [\"...\"], \"agreements\": "
                        "[\"...\"], \"conflicts\": [\"...\"], \"gaps\": [\"...\"], "
                        "\"claims\": [{\"text\": \"...\", \"paper_ids\": [\"paper_...\"]}]}. "
                        "All five top-level fields must be JSON arrays. Every claim must contain "
                        "text and paper_ids copied exactly from the supplied cards. Do not invent "
                        "citations or claim novelty."
                    ),
                    user=json.dumps(cards, ensure_ascii=False, default=str),
                )
                if not isinstance(response, dict):
                    raise ValueError("synthesis was not an object")
                valid_papers = {str(card["paper_id"]) for card in cards if card}
                claims: list[dict[str, Any]] = []
                for raw_claim in response.get("claims", []):
                    if not isinstance(raw_claim, dict):
                        continue
                    paper_ids = [
                        str(item)
                        for item in raw_claim.get("paper_ids", [])
                        if str(item) in valid_papers
                    ]
                    text = str(raw_claim.get("text", "")).strip()
                    if text and paper_ids:
                        claims.append(
                            {
                                "claim_id": new_id("claim"),
                                "text": text[:3000],
                                "paper_ids": list(dict.fromkeys(paper_ids)),
                                "source_count": len(set(paper_ids)),
                                "single_source": len(set(paper_ids)) < 2,
                                "status": (
                                    "supported" if len(set(paper_ids)) >= 2 else "single_source"
                                ),
                            }
                        )
                if not claims:
                    raise ValueError("synthesis had no source-bound claims")
                item = {
                    "synthesis_id": new_id("synthesis"),
                    "project_id": project_id,
                    "title": request.title,
                    "version": len(self.list_syntheses(project_id)) + 1,
                    "themes": self._string_list(response.get("themes"), limit=20),
                    "agreements": self._string_list(response.get("agreements"), limit=20),
                    "conflicts": self._string_list(response.get("conflicts"), limit=20),
                    "gaps": self._string_list(response.get("gaps"), limit=20),
                    "claims": claims,
                    "reading_card_ids": request.reading_card_ids,
                    "status": ArtifactStatus.DRAFT.value,
                    "created_at": utc_now().isoformat(),
                }
                self.store.put(
                    "synthesis_v2",
                    item["synthesis_id"],
                    item,
                    project_id=project_id,
                    partition="knowledge",
                )
                self._finish_run(
                    run,
                    status=TaskStatus.COMPLETED,
                    result_ref=item["synthesis_id"],
                )
                return item
            except Exception as exc:
                self._finish_run(
                    run,
                    status=TaskStatus.BLOCKED,
                    blocker=f"综合生成失败：{type(exc).__name__}",
                )
                if isinstance(exc, WorkbenchError):
                    raise
                raise WorkbenchError(
                    status_code=422,
                    code="synthesis_invalid",
                    message="模型输出没有形成来源绑定的跨论文综合。",
                    retryable=True,
                    resolution="检查阅读卡和模型后重试。",
                    details={"run_id": run.run_id, "error_type": type(exc).__name__},
                ) from exc

        return self._idempotent(f"v2:synthesis:{project_id}", idempotency_key, create)

    def list_reports(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("report_v2", project_id=project_id)

    def create_report(
        self,
        project_id: str,
        request: ReportCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)
        self._require_llm()
        synthesis = self.store.get("synthesis_v2", request.synthesis_id)
        briefs = self.list_briefs(project_id)
        if synthesis is None or synthesis.get("project_id") != project_id:
            raise WorkbenchError(
                status_code=422,
                code="synthesis_required",
                message="生成报告需要当前项目的文献综合。",
            )
        if not any(item.get("confirmed") for item in briefs):
            raise WorkbenchError(
                status_code=409,
                code="confirmed_brief_required",
                message="生成报告前必须确认 Research Brief。",
                resolution="返回 Idea 工作坊确认研究问题与范围。",
            )

        def create() -> dict[str, Any]:
            run = self._run(project_id, "research_report", request.model_dump(mode="json"))
            try:
                response = self.llm.complete_json(
                    system=(
                        "Write an evidence-bounded research report from the supplied brief and "
                        "synthesis. Return exactly one JSON object with this shape: "
                        "{\"sections\": {\"scope\": \"...\", \"search_method\": \"...\", "
                        "\"synthesis\": \"...\", \"conflicts\": \"...\", \"gaps\": \"...\", "
                        "\"limitations\": \"...\", \"next_steps\": \"...\", "
                        "\"references\": \"...\"}, \"claim_ids\": [\"claim_...\"]}. All "
                        "eight required sections must be non-empty strings nested under sections. "
                        "claim_ids must be a non-empty JSON array containing only IDs copied "
                        "exactly from the supplied synthesis claims. Do not put section fields at "
                        "the top level. Do not add paper IDs, numbers, or facts absent from input."
                    ),
                    user=json.dumps(
                        {"brief": briefs[-1], "synthesis": synthesis},
                        ensure_ascii=False,
                        default=str,
                    ),
                )
                sections = response.get("sections") if isinstance(response, dict) else None
                required = {
                    "scope",
                    "search_method",
                    "synthesis",
                    "conflicts",
                    "gaps",
                    "limitations",
                    "next_steps",
                    "references",
                }
                if not isinstance(sections, dict) or not required.issubset(sections):
                    raise ValueError("report sections were incomplete")
                if any(not str(sections[key]).strip() for key in required):
                    raise ValueError("report contained an empty section")
                known_claims = {item["claim_id"] for item in synthesis["claims"]}
                used_claims = [
                    str(item) for item in response.get("claim_ids", []) if str(item) in known_claims
                ]
                if not used_claims:
                    raise ValueError("report did not reference synthesis claims")
                text = "\n".join(str(value) for value in sections.values())
                if re.search(r"\b(?:TODO|TBD)\b|待填写|界面预览", text, re.IGNORECASE):
                    raise ValueError("report contained a placeholder or preview marker")
                item = {
                    "report_id": new_id("report"),
                    "project_id": project_id,
                    "synthesis_id": request.synthesis_id,
                    "title": request.title,
                    "version": len(self.list_reports(project_id)) + 1,
                    "sections": {key: str(value).strip() for key, value in sections.items()},
                    "claim_ids": list(dict.fromkeys(used_claims)),
                    "status": ArtifactStatus.REVIEWED.value,
                    "quality": {
                        "unknown_citations": 0,
                        "empty_sections": 0,
                        "placeholder_markers": 0,
                    },
                    "created_at": utc_now().isoformat(),
                }
                self.store.put(
                    "report_v2",
                    item["report_id"],
                    item,
                    project_id=project_id,
                    partition="projects",
                )
                self._finish_run(run, status=TaskStatus.COMPLETED, result_ref=item["report_id"])
                return item
            except Exception as exc:
                self._finish_run(
                    run,
                    status=TaskStatus.BLOCKED,
                    blocker=f"报告质量校验失败：{type(exc).__name__}",
                )
                if isinstance(exc, WorkbenchError):
                    raise
                raise WorkbenchError(
                    status_code=422,
                    code="report_quality_failed",
                    message="研究报告没有通过结构或证据质量门。",
                    retryable=True,
                    resolution="检查 Brief、综合和模型输出后重试。",
                    details={"run_id": run.run_id, "error_type": type(exc).__name__},
                ) from exc

        return self._idempotent(f"v2:report:{project_id}", idempotency_key, create)

    def approve_report(self, report_id: str, request: ReportApproval) -> dict[str, Any]:
        report = self.store.get("report_v2", report_id)
        if report is None:
            raise WorkbenchError(
                status_code=404,
                code="report_not_found",
                message="研究报告不存在。",
            )
        status = ArtifactStatus.ACCEPTED.value if request.approved else ArtifactStatus.DRAFT.value
        updated = {
            **report,
            "status": status,
            "approval": {
                "reviewer": request.reviewer,
                "note": request.note,
                "approved": request.approved,
                "created_at": utc_now().isoformat(),
            },
        }
        self.store.put(
            "report_v2",
            report_id,
            updated,
            project_id=report["project_id"],
            partition="projects",
        )
        return updated

    def list_manuscripts(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("manuscript_v2", project_id=project_id)

    def create_manuscript(
        self,
        project_id: str,
        request: ManuscriptCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)
        self._require_llm()
        report = self.store.get("report_v2", request.report_id)
        if report is None or report.get("project_id") != project_id:
            raise WorkbenchError(
                status_code=404,
                code="report_not_found",
                message="研究报告不存在。",
            )
        if report.get("status") != ArtifactStatus.ACCEPTED.value:
            raise WorkbenchError(
                status_code=409,
                code="report_approval_required",
                message="只有人工确认的研究报告才能升级为论文稿。",
                resolution="先在研究报告页完成确认。",
            )

        def create() -> dict[str, Any]:
            run = self._run(project_id, "manuscript", request.model_dump(mode="json"))
            try:
                response = self.llm.complete_json(
                    system=(
                        "Convert the approved research report into an academic manuscript draft "
                        "for the requested venue. Return exactly one JSON object with this shape: "
                        "{\"title\": \"...\", \"outline\": [\"Introduction\", \"Results\", "
                        "\"Discussion\"], \"sections\": {\"Introduction\": \"...\", "
                        "\"Results\": \"...\", \"Discussion\": \"...\"}, \"claim_ids\": "
                        "[\"claim_...\"]}. outline and claim_ids must be JSON arrays, "
                        "sections must "
                        "be an object with at least three non-empty substantive sections, and "
                        "claim_ids must copy only IDs from the approved report. Preserve every "
                        "evidence boundary and do not add citations, numbers, experiments, "
                        "or claims."
                    ),
                    user=json.dumps(
                        {
                            "venue": request.venue,
                            "article_type": request.article_type,
                            "report": report,
                        },
                        ensure_ascii=False,
                        default=str,
                    ),
                )
                if not isinstance(response, dict) or not isinstance(response.get("sections"), dict):
                    raise ValueError("manuscript did not satisfy the section contract")
                sections = {
                    str(key): str(value).strip()
                    for key, value in response["sections"].items()
                    if str(value).strip()
                }
                if len(sections) < 3:
                    raise ValueError("manuscript had fewer than three substantive sections")
                known_claims = set(report["claim_ids"])
                used_claims = [
                    str(item) for item in response.get("claim_ids", []) if str(item) in known_claims
                ]
                if not used_claims:
                    raise ValueError("manuscript lost report claim bindings")
                item = {
                    "manuscript_id": new_id("manuscript_v2"),
                    "project_id": project_id,
                    "report_id": request.report_id,
                    "venue": request.venue,
                    "article_type": request.article_type,
                    "title": str(response.get("title", report["title"]))[:500],
                    "outline": self._string_list(response.get("outline"), limit=30),
                    "sections": sections,
                    "claim_ids": list(dict.fromkeys(used_claims)),
                    "version": len(self.list_manuscripts(project_id)) + 1,
                    "status": ArtifactStatus.DRAFT.value,
                    "release_ready": False,
                    "created_at": utc_now().isoformat(),
                }
                self.store.put(
                    "manuscript_v2",
                    item["manuscript_id"],
                    item,
                    project_id=project_id,
                    partition="projects",
                )
                self._finish_run(
                    run,
                    status=TaskStatus.COMPLETED,
                    result_ref=item["manuscript_id"],
                )
                return item
            except Exception as exc:
                self._finish_run(
                    run,
                    status=TaskStatus.BLOCKED,
                    blocker=f"论文稿质量校验失败：{type(exc).__name__}",
                )
                raise WorkbenchError(
                    status_code=422,
                    code="manuscript_quality_failed",
                    message="论文稿没有通过结构或证据继承校验。",
                    retryable=True,
                    resolution="保留已确认报告，检查模型后重试升级。",
                    details={"run_id": run.run_id, "error_type": type(exc).__name__},
                ) from exc

        return self._idempotent(f"v2:manuscript:{project_id}", idempotency_key, create)

    def revise_manuscript(
        self,
        manuscript_id: str,
        request: ManuscriptRevisionCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        base = self.store.get("manuscript_v2", manuscript_id)
        if base is None:
            raise WorkbenchError(
                status_code=404,
                code="manuscript_not_found",
                message="论文稿不存在。",
            )

        def create() -> dict[str, Any]:
            sections = {
                str(key).strip(): str(value).strip()
                for key, value in request.sections.items()
                if str(key).strip() and str(value).strip()
            }
            if len(sections) < 3:
                raise WorkbenchError(
                    status_code=422,
                    code="manuscript_sections_incomplete",
                    message="论文稿至少需要三个非空章节。",
                    resolution="保留完整章节后再保存新版本。",
                )
            current = self.list_manuscripts(base["project_id"])
            item = {
                **base,
                "manuscript_id": new_id("manuscript_v2"),
                "parent_version_id": manuscript_id,
                "title": request.title,
                "sections": sections,
                "version": max(int(item.get("version", 0)) for item in current) + 1,
                "status": ArtifactStatus.DRAFT.value,
                "release_ready": False,
                "revision_note": request.note,
                "created_at": utc_now().isoformat(),
            }
            self.store.put(
                "manuscript_v2",
                item["manuscript_id"],
                item,
                project_id=base["project_id"],
                partition="projects",
            )
            return item

        return self._idempotent(
            f"v2:manuscript-revision:{manuscript_id}",
            idempotency_key,
            create,
        )

    def approve_manuscript(self, manuscript_id: str, request: ReportApproval) -> dict[str, Any]:
        manuscript = self.store.get("manuscript_v2", manuscript_id)
        if manuscript is None:
            raise WorkbenchError(
                status_code=404,
                code="manuscript_not_found",
                message="论文稿不存在。",
            )
        reviews = [
            item
            for item in self.list_reviews(manuscript["project_id"])
            if item.get("target_type") == "manuscript"
            and item.get("target_id") == manuscript_id
        ]
        passing_review = next(
            (item for item in reversed(reviews) if item.get("verdict") == "pass"),
            None,
        )
        if request.approved and passing_review is None:
            raise WorkbenchError(
                status_code=409,
                code="manuscript_review_required",
                message="只有通过确定性审核的论文版本才能确认定稿。",
                resolution="先在审核修改页对当前论文版本执行审核并处理全部 finding。",
            )
        updated = {
            **manuscript,
            "status": (
                ArtifactStatus.ACCEPTED.value if request.approved else ArtifactStatus.DRAFT.value
            ),
            "release_ready": False,
            "approved_by": request.reviewer,
            "approval_note": request.note,
            "approved_at": utc_now().isoformat(),
            "review_id": passing_review.get("review_id") if passing_review else None,
        }
        self.store.put(
            "manuscript_v2",
            manuscript_id,
            updated,
            project_id=manuscript["project_id"],
            partition="projects",
        )
        return updated

    def list_reviews(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("review_v2", project_id=project_id)

    def create_review(
        self,
        project_id: str,
        request: ReviewCreate,
        *,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        self._project(project_id)
        kind = "report_v2" if request.target_type == "report" else "manuscript_v2"
        target = self.store.get(kind, request.target_id)
        if target is None or target.get("project_id") != project_id:
            raise WorkbenchError(
                status_code=404,
                code="review_target_not_found",
                message="审核目标不存在或不属于当前项目。",
            )

        def create() -> dict[str, Any]:
            findings: list[dict[str, Any]] = []
            sections = target.get("sections", {})
            if not isinstance(sections, dict) or any(
                not str(value).strip() for value in sections.values()
            ):
                findings.append(
                    {
                        "finding_id": new_id("finding"),
                        "severity": "blocker",
                        "category": "structure",
                        "message": "存在空章节。",
                        "rollback_target": request.target_type,
                        "status": "open",
                    }
                )
            if not target.get("claim_ids"):
                findings.append(
                    {
                        "finding_id": new_id("finding"),
                        "severity": "blocker",
                        "category": "evidence",
                        "message": "产物没有 claim 绑定。",
                        "rollback_target": "synthesis",
                        "status": "open",
                    }
                )
            item = {
                "review_id": new_id("review_v2"),
                "project_id": project_id,
                "target_type": request.target_type,
                "target_id": request.target_id,
                "verdict": "revise" if findings else "pass",
                "findings": findings,
                "checked_claim_ids": target.get("claim_ids", []),
                "created_at": utc_now().isoformat(),
            }
            self.store.put(
                "review_v2",
                item["review_id"],
                item,
                project_id=project_id,
                partition="governance",
            )
            return item

        return self._idempotent(f"v2:review:{project_id}", idempotency_key, create)

    def resolve_finding(
        self,
        review_id: str,
        request: FindingResolution,
    ) -> dict[str, Any]:
        review = self.store.get("review_v2", review_id)
        if review is None:
            raise WorkbenchError(
                status_code=404,
                code="review_not_found",
                message="审核记录不存在。",
            )
        found = False
        findings: list[dict[str, Any]] = []
        for finding in review.get("findings", []):
            if finding.get("finding_id") == request.finding_id:
                finding = {
                    **finding,
                    "status": request.status,
                    "resolution_note": request.note,
                    "resolved_at": utc_now().isoformat(),
                }
                found = True
            findings.append(finding)
        if not found:
            raise WorkbenchError(
                status_code=404,
                code="finding_not_found",
                message="审核问题不存在。",
            )
        updated = {
            **review,
            "findings": findings,
            "verdict": (
                "pass"
                if all(item.get("status") in {"resolved", "wont_fix"} for item in findings)
                else "revise"
            ),
            "updated_at": utc_now().isoformat(),
        }
        self.store.put(
            "review_v2",
            review_id,
            updated,
            project_id=review["project_id"],
            partition="governance",
        )
        return updated

    def list_evidence(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return [item.model_dump(mode="json") for item in self.evidence.list(project_id)]

    def list_files(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        root = self.projects.project_path(project_id)
        if not root.is_dir():
            return []
        files: list[dict[str, Any]] = []
        for path in sorted(item for item in root.rglob("*") if item.is_file()):
            resolved = path.resolve()
            if not resolved.is_relative_to(root):
                continue
            relative = resolved.relative_to(root).as_posix()
            files.append(
                {
                    "path": relative,
                    "relative_path": relative,
                    "name": path.name,
                    "size": path.stat().st_size,
                    "suffix": path.suffix.lower(),
                }
            )
        return files

    def import_document(
        self,
        project_id: str,
        *,
        filename: str,
        content: bytes,
        license_name: str,
        paper_id: str | None = None,
    ) -> dict[str, Any]:
        self._project(project_id)
        if license_name not in {"open_access", "user_authorized"}:
            raise WorkbenchError(
                status_code=400,
                code="document_license_required",
                message="全文必须标记为开放获取或用户授权。",
            )
        paper = None
        if paper_id:
            paper = self.store.get("paper", paper_id)
            if paper is None or paper.get("project_id") != project_id:
                raise WorkbenchError(
                    status_code=404,
                    code="paper_not_found",
                    message="要绑定全文的论文不在当前项目中。",
                )
        suffix = Path(filename).suffix.lower()
        if suffix not in {".pdf", ".txt", ".md"}:
            raise WorkbenchError(
                status_code=415,
                code="unsupported_document_type",
                message="首版只接受 PDF、TXT 和 Markdown 文件。",
            )
        if len(content) > 25 * 1024 * 1024:
            raise WorkbenchError(
                status_code=413,
                code="document_too_large",
                message="文件超过 25 MB 限制。",
            )
        safe_name = re.sub(r"[^A-Za-z0-9._\-\u4e00-\u9fff]+", "_", Path(filename).name)
        document_id = new_id("document")
        root = self.projects.project_path(project_id)
        target = (root / "01_sources" / "uploads" / f"{document_id}_{safe_name}").resolve()
        if not target.is_relative_to(root):
            raise WorkbenchError(
                status_code=400,
                code="invalid_document_path",
                message="文件名无法安全保存。",
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        checksum = "sha256:" + hashlib.sha256(content).hexdigest()
        parse_status = "parsed"
        page_count = 0
        extracted_text = ""
        try:
            if suffix == ".pdf":
                reader = PdfReader(io.BytesIO(content))
                pages = [(page.extract_text() or "").strip() for page in reader.pages]
                page_count = len(pages)
                extracted_text = "\n\n".join(
                    f"[Page {index}]\n{text}"
                    for index, text in enumerate(pages, start=1)
                    if text
                )
            else:
                extracted_text = content.decode("utf-8", errors="replace").strip()
        except Exception:
            parse_status = "parse_failed"
        if not extracted_text.strip():
            parse_status = "parse_failed"
        parsed_path: Path | None = None
        if parse_status == "parsed":
            parsed_path = (root / "01_sources" / "parsed" / f"{document_id}.txt").resolve()
            if not parsed_path.is_relative_to(root):
                raise WorkbenchError(
                    status_code=400,
                    code="invalid_document_path",
                    message="解析文件路径无法安全保存。",
                )
            parsed_path.parent.mkdir(parents=True, exist_ok=True)
            parsed_path.write_text(extracted_text, encoding="utf-8")
        item = {
            "document_id": document_id,
            "project_id": project_id,
            "filename": safe_name,
            "path": str(target),
            "relative_path": target.relative_to(root).as_posix(),
            "media_type": suffix.lstrip("."),
            "checksum": checksum,
            "license": license_name,
            "paper_id": paper_id,
            "parse_status": parse_status,
            "page_count": page_count,
            "extracted_text_path": str(parsed_path) if parsed_path else None,
            "created_at": utc_now().isoformat(),
        }
        self.store.put(
            "document_v2",
            document_id,
            item,
            project_id=project_id,
            partition="projects",
        )
        if parse_status != "parsed":
            raise WorkbenchError(
                status_code=422,
                code="document_parse_failed",
                message="文件已安全保存，但没有解析出可读正文。",
                retryable=True,
                resolution="确认 PDF 含可复制文字；扫描件需要先进行 OCR。",
                details={"document_id": document_id},
            )
        if paper is not None and parsed_path is not None:
            updated_paper = {
                **paper,
                "license": license_name,
                "document_id": document_id,
                "document_status": "parsed",
                "full_text_path": str(parsed_path),
                "full_text_checksum": checksum,
                "full_text_page_count": page_count,
            }
            self.store.put(
                "paper",
                paper_id,
                updated_paper,
                project_id=project_id,
                partition="papers",
            )
        return item

    def list_runs(self, project_id: str) -> list[dict[str, Any]]:
        self._project(project_id)
        return self.store.list("workbench_run", project_id=project_id)

    def cancel_run(self, run_id: str) -> dict[str, Any]:
        raw = self.store.get("workbench_run", run_id)
        if raw is None:
            raise WorkbenchError(status_code=404, code="run_not_found", message="运行记录不存在。")
        if raw.get("status") in {TaskStatus.COMPLETED.value, TaskStatus.CANCELED.value}:
            return raw
        run = WorkbenchRun.model_validate(raw)
        return self._finish_run(run, status=TaskStatus.CANCELED).model_dump(mode="json")

    def resume_run(self, run_id: str) -> dict[str, Any]:
        raw = self.store.get("workbench_run", run_id)
        if raw is None:
            raise WorkbenchError(status_code=404, code="run_not_found", message="运行记录不存在。")
        if raw.get("status") not in {
            TaskStatus.BLOCKED.value,
            TaskStatus.FAILED.value,
            TaskStatus.CANCELED.value,
        }:
            raise WorkbenchError(
                status_code=409,
                code="run_not_resumable",
                message="只有 blocked、failed 或 canceled 的运行可以恢复。",
            )
        project_id = raw["project_id"]
        payload = raw.get("request_payload") or {}
        task_type = raw.get("task_type")
        dispatch = {
            "literature_search": lambda: self.start_search(
                project_id, SearchCreate.model_validate(payload), idempotency_key=None
            ),
            "reading_card": lambda: self.create_reading_card(
                project_id, ReadingCardCreate.model_validate(payload), idempotency_key=None
            ),
            "synthesis": lambda: self.create_synthesis(
                project_id, SynthesisCreate.model_validate(payload), idempotency_key=None
            ),
            "research_report": lambda: self.create_report(
                project_id, ReportCreate.model_validate(payload), idempotency_key=None
            ),
            "manuscript": lambda: self.create_manuscript(
                project_id, ManuscriptCreate.model_validate(payload), idempotency_key=None
            ),
        }
        if task_type not in dispatch:
            raise WorkbenchError(
                status_code=409,
                code="resume_requires_source_action",
                message="该短任务需要从原工作区重新提交，系统不会重复写入用户输入。",
                resolution="返回对应工作区并再次执行。",
            )
        before = {item["run_id"] for item in self.list_runs(project_id)}
        result = dispatch[task_type]()
        created = [item for item in self.list_runs(project_id) if item["run_id"] not in before]
        if created:
            latest = created[-1]
            latest["retry_of"] = run_id
            self.store.put(
                "workbench_run",
                latest["run_id"],
                latest,
                project_id=project_id,
                partition="runs",
            )
        return {"resumed_from": run_id, "result": result, "run": created[-1] if created else None}

    def run_events(self, run_id: str) -> list[dict[str, Any]]:
        run = self.store.get("workbench_run", run_id)
        if run is None:
            raise WorkbenchError(
                status_code=404,
                code="run_not_found",
                message="运行记录不存在。",
            )
        events = self.store.list("run_event", project_id=run["project_id"])
        return sorted(
            [event for event in events if event["run_id"] == run_id],
            key=lambda event: event["sequence"],
        )

    def knowledge_search(self, project_id: str, query: str) -> list[dict[str, Any]]:
        self._project(project_id)
        if not query.strip():
            return []
        kinds = ("reading_card", "synthesis_v2", "report_v2", "manuscript_v2")
        hits: list[dict[str, Any]] = []
        needle = query.casefold()
        for kind in kinds:
            for item in self.store.list(kind, project_id=project_id):
                text = json.dumps(item, ensure_ascii=False, default=str)
                if needle in text.casefold():
                    hits.append(
                        {
                            "kind": kind,
                            "record_id": next(
                                (
                                    str(value)
                                    for key, value in item.items()
                                    if key.endswith("_id") and key != "project_id"
                                ),
                                "",
                            ),
                            "title": item.get("title") or item.get("research_question") or kind,
                            "snippet": text[:500],
                        }
                    )
        return hits[:50]
