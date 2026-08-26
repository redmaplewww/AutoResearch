from __future__ import annotations

import json
from io import BytesIO

import httpx
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from autoresearch.api import create_api
from autoresearch.application import AutoResearchApplication


class WorkbenchTestLLM:
    available = True

    @staticmethod
    def complete_json(*, system: str, user: str):
        if "AutoResearch orchestrator" in system:
            return {
                "reply": "需要先界定研究对象、比较边界和停止条件。",
                "questions": ["目标人群是什么？"],
                "assumptions": ["当前只做文献研究"],
                "stop_conditions": ["覆盖两个独立来源"],
            }
        if "Synthesize only" in system:
            cards = json.loads(user)
            return {
                "themes": ["measurement"],
                "agreements": ["Both records address the registered question."],
                "conflicts": [],
                "gaps": ["Full-text verification remains pending."],
                "claims": [
                    {
                        "text": "Two independent records support the bounded comparison.",
                        "paper_ids": [card["paper_id"] for card in cards],
                    }
                ],
            }
        if "reading card" in system:
            return {
                "method": "Source-bound abstract extraction",
                "setting": "Reported study setting",
                # Some OpenAI-compatible providers return a scalar for a requested
                # one-item array. The workbench must normalize that valid content.
                "findings": "The abstract reports a bounded association.",
                "limitations": "Only the abstract was available.",
                "quoted_support": "bounded association",
                "locators": "p.1",
            }
        if "academic manuscript draft" in system:
            payload = json.loads(user)
            return {
                "title": "A bounded synthesis of the registered question",
                "outline": ["Introduction", "Results", "Discussion"],
                "sections": {
                    "Introduction": "The approved report defines a bounded question.",
                    "Results": "Two stored records support the bounded comparison.",
                    "Discussion": "Interpretation remains limited to supplied evidence.",
                },
                "claim_ids": payload["report"]["claim_ids"],
            }
        if "research report" in system:
            payload = json.loads(user)
            claim_id = payload["synthesis"]["claims"][0]["claim_id"]
            return {
                "sections": {
                    "scope": "The report covers the confirmed question.",
                    "search_method": "Two user-authorized records were screened.",
                    "synthesis": "The bounded comparison is supported by two records.",
                    "conflicts": "No conflict was identified in the supplied records.",
                    "gaps": "Full-text verification remains pending.",
                    "limitations": "Only supplied abstracts were used.",
                    "next_steps": "Verify the claim against authorized full texts.",
                    "references": "References resolve to the stored paper records.",
                },
                "claim_ids": [claim_id],
            }
        raise AssertionError(f"Unexpected workbench prompt: {system[:80]}")


@pytest.mark.anyio
async def test_v2_customer_journey_is_persisted_and_evidence_gated(
    runtime: AutoResearchApplication,
):
    runtime.llm = WorkbenchTestLLM()
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        project_payload = {
            "project_id": "v2-journey",
            "title": "V2 journey",
            "description": "A source-bound literature project.",
            "target_output": "research_report",
        }
        first = await client.post(
            "/api/v1/projects",
            headers={"Idempotency-Key": "create-v2"},
            json=project_payload,
        )
        repeated = await client.post(
            "/api/v1/projects",
            headers={"Idempotency-Key": "create-v2"},
            json=project_payload,
        )
        assert first.status_code == 201
        assert repeated.json() == first.json()

        idea = await client.post(
            "/api/v1/projects/v2-journey/idea/messages",
            json={"content": "Compare two measurement approaches.", "request_reply": True},
        )
        assert idea.status_code == 201
        assert idea.json()["assistant_message"]["content"]

        brief = await client.post(
            "/api/v1/projects/v2-journey/briefs",
            json={
                "research_question": "How do the approaches differ?",
                "scope": "Authorized literature only.",
                "audience": "researcher",
                "stop_conditions": ["two independent sources"],
                "confirmed": True,
            },
        )
        assert brief.status_code == 201

        paper_ids = []
        for number in (1, 2):
            response = await client.post(
                "/api/v1/projects/v2-journey/papers",
                json={
                    "title": f"Real record {number}",
                    "abstract": f"Abstract {number} reports a bounded association.",
                    "doi": f"10.1000/v2-{number}",
                    "source": "user_import",
                    "license": "metadata_only",
                },
            )
            assert response.status_code == 201
            paper_ids.append(response.json()["paper_id"])

        card_ids = []
        for paper_id in paper_ids:
            response = await client.post(
                "/api/v1/projects/v2-journey/reading-cards",
                json={"paper_id": paper_id, "research_question": "What is reported?"},
            )
            assert response.status_code == 201
            card = response.json()
            assert card["findings"] == ["The abstract reports a bounded association."]
            assert card["limitations"] == ["Only the abstract was available."]
            card_ids.append(card["card_id"])

        synthesis = await client.post(
            "/api/v1/projects/v2-journey/syntheses",
            json={"title": "Two-source synthesis", "reading_card_ids": card_ids},
        )
        assert synthesis.status_code == 201, synthesis.text
        synthesis_data = synthesis.json()
        assert synthesis_data["claims"][0]["single_source"] is False

        report = await client.post(
            "/api/v1/projects/v2-journey/reports",
            json={"synthesis_id": synthesis_data["synthesis_id"], "title": "Report"},
        )
        assert report.status_code == 201
        report_data = report.json()
        assert report_data["quality"]["unknown_citations"] == 0

        blocked_manuscript = await client.post(
            "/api/v1/projects/v2-journey/manuscripts",
            json={"report_id": report_data["report_id"], "venue": "Test Journal"},
        )
        assert blocked_manuscript.status_code == 409
        assert blocked_manuscript.json()["code"] == "report_approval_required"

        approved = await client.post(
            f"/api/v1/reports/{report_data['report_id']}/approve",
            json={"approved": True, "reviewer": "local-user", "note": "checked"},
        )
        assert approved.json()["status"] == "accepted"

        manuscript = await client.post(
            "/api/v1/projects/v2-journey/manuscripts",
            json={"report_id": report_data["report_id"], "venue": "Test Journal"},
        )
        assert manuscript.status_code == 201
        manuscript_data = manuscript.json()
        assert manuscript_data["claim_ids"] == report_data["claim_ids"]

        revision = await client.post(
            f"/api/v1/manuscripts/{manuscript_data['manuscript_id']}/versions",
            json={
                "title": manuscript_data["title"],
                "sections": manuscript_data["sections"],
                "note": "manual clarification",
            },
        )
        assert revision.status_code == 201
        assert revision.json()["parent_version_id"] == manuscript_data["manuscript_id"]

        premature_approval = await client.post(
            f"/api/v1/manuscripts/{revision.json()['manuscript_id']}/approve",
            json={"approved": True, "reviewer": "local-user", "note": "too early"},
        )
        assert premature_approval.status_code == 409
        assert premature_approval.json()["code"] == "manuscript_review_required"

        review = await client.post(
            "/api/v1/projects/v2-journey/reviews",
            json={"target_type": "manuscript", "target_id": revision.json()["manuscript_id"]},
        )
        assert review.status_code == 201
        assert review.json()["verdict"] == "pass"

        final = await client.post(
            f"/api/v1/manuscripts/{revision.json()['manuscript_id']}/approve",
            json={"approved": True, "reviewer": "local-user", "note": "finalized"},
        )
        assert final.status_code == 200
        assert final.json()["status"] == "accepted"
        assert final.json()["review_id"] == review.json()["review_id"]
        assert final.json()["release_ready"] is False

        reopened = await client.get("/api/v1/projects/v2-journey/manuscripts")
        evidence = await client.get("/api/v1/projects/v2-journey/evidence")
        runs = await client.get("/api/v1/projects/v2-journey/runs")
        assert len(reopened.json()) == 2
        assert len(evidence.json()) >= 4
        assert all(item["status"] == "completed" for item in runs.json())


def _text_pdf(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): writer._add_object(font)}  # noqa: SLF001
            )
        }
    )
    stream = DecodedStreamObject()
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)  # noqa: SLF001
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


@pytest.mark.anyio
async def test_v2_open_access_pdf_is_parsed_bound_and_read_with_page_locator(
    runtime: AutoResearchApplication,
):
    runtime.llm = WorkbenchTestLLM()
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/projects",
            json={"project_id": "oa-fulltext", "title": "OA full text", "description": ""},
        )
        paper = await client.post(
            "/api/v1/projects/oa-fulltext/papers",
            json={
                "title": "Open access molecular dynamics paper",
                "doi": "10.1000/oa-fulltext",
                "source": "user_import",
                "license": "metadata_only",
            },
        )
        paper_id = paper.json()["paper_id"]
        upload = await client.post(
            "/api/v1/projects/oa-fulltext/documents",
            data={"license_name": "open_access", "paper_id": paper_id},
            files={
                "file": (
                    "open-access.pdf",
                    _text_pdf("Molecular dynamics identifies bounded void growth in copper."),
                    "application/pdf",
                )
            },
        )
        assert upload.status_code == 201, upload.text
        assert upload.json()["parse_status"] == "parsed"
        assert upload.json()["page_count"] == 1
        assert upload.json()["paper_id"] == paper_id

        stored_paper = (await client.get("/api/v1/projects/oa-fulltext/papers")).json()[0]
        assert stored_paper["document_status"] == "parsed"
        assert stored_paper["full_text_page_count"] == 1
        assert stored_paper["license"] == "open_access"

        card = await client.post(
            "/api/v1/projects/oa-fulltext/reading-cards",
            json={"paper_id": paper_id, "research_question": "What void growth is reported?"},
        )
        assert card.status_code == 201, card.text
        assert card.json()["locators"] == ["p.1"]
        evidence = (await client.get("/api/v1/projects/oa-fulltext/evidence")).json()
        reading_evidence = next(item for item in evidence if item["title"].startswith("Reading"))
        assert reading_evidence["grade"] == "E2"
        assert reading_evidence["locator"] == "p.1"
        assert reading_evidence["checksum"].startswith("sha256:")


@pytest.mark.anyio
async def test_v2_offline_degradation_saves_inputs_without_fake_outputs(
    runtime: AutoResearchApplication,
):
    runtime.llm.available = False
    transport = httpx.ASGITransport(app=create_api(runtime))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/projects",
            json={"project_id": "offline-v2", "title": "Offline", "description": ""},
        )
        response = await client.post(
            "/api/v1/projects/offline-v2/idea/messages",
            json={"content": "Keep this idea.", "request_reply": True},
        )
        assert response.status_code == 503
        assert response.json()["code"] == "capability_unavailable"
        messages = await client.get("/api/v1/projects/offline-v2/idea/messages")
        assert [item["role"] for item in messages.json()] == ["user"]
        search = await client.post(
            "/api/v1/projects/offline-v2/searches",
            json={"queries": ["must not be fabricated"]},
        )
        assert search.status_code == 503
        assert (await client.get("/api/v1/projects/offline-v2/papers")).json() == []
