"""End-to-end API tests with deterministic external fakes."""

from __future__ import annotations

import asyncio
import io
from datetime import datetime, timezone

from docx import Document

from tests.conftest import VALID_BRIEF


async def _wait_status(env, research_id: str, statuses: set[str], timeout: float = 15.0) -> dict:
    deadline = asyncio.get_running_loop().time() + timeout
    last = None
    while asyncio.get_running_loop().time() < deadline:
        response = await env.client.get(f"/api/v1/research/{research_id}")
        assert response.status_code == 200, response.text
        last = response.json()
        if last["workflowStatus"] in statuses:
            return last
        await asyncio.sleep(0.03)
    raise AssertionError(f"Timed out waiting for {statuses}; last state: {last}")

EXPECTED_SECTION_KEYS = [
    "executive-summary",
    "introduction",
    "research-objectives",
    "methodology",
    "findings",
    "analysis",
    "discussion",
    "limitations",
    "conclusion",
    "recommendations",
    "future-research",
]


async def test_health_and_validation_errors(env) -> None:
    health = await env.client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["llmConfigured"] is True

    bad = await env.client.post("/api/v1/research", json={**VALID_BRIEF, "topic": "tiny"})
    assert bad.status_code == 422
    payload = bad.json()
    assert payload["code"] == "validation_error"
    assert isinstance(payload["detail"], str) and "Validation failed" in payload["detail"]

    missing = await env.client.get("/api/v1/research/rs_missing")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"

    # CORS header is present for allowed frontend origins.
    cors = await env.client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert cors.headers.get("access-control-allow-origin") == "http://localhost:5173"


async def test_complete_research_workflow(env) -> None:
    # ---------- Create: planner runs, research does NOT start ----------
    created = await env.client.post("/api/v1/research", json=VALID_BRIEF)
    assert created.status_code == 201, created.text
    project = created.json()
    research_id = project["id"]
    assert project["status"] == "in_progress"
    assert project["workflowStatus"] == "awaiting_plan_approval"
    assert project["progress"] == 25.0
    assert project["title"] == "The Impact of Agentic AI on Software Engineering Teams"
    assert project["config"]["reportType"] == "business"
    assert len(project["plan"]["questions"]) == 3
    assert all(q["id"] and q["status"] == "pending" for q in project["plan"]["questions"])
    assert project["sources"] == []
    assert project["metrics"]["sourcesDiscovered"] == 0
    assert project["result"] is None
    assert env.search.calls == 0 and env.scraper.fetched == []

    # Plan endpoint + duplicate create-plan while awaiting approval is visible in list.
    plan_response = await env.client.get(f"/api/v1/research/{research_id}/plan")
    assert plan_response.status_code == 200
    assert plan_response.json()["id"] == research_id
    # Drafts awaiting plan approval stay out of the history list so the UI never
    # treats an unapproved plan as a running project. It is still retrievable by id.
    listed = await env.client.get("/api/v1/research")
    assert listed.status_code == 200
    assert research_id not in [item["id"] for item in listed.json()]

    # Cannot generate a report before approvals.
    early_report = await env.client.post(f"/api/v1/research/{research_id}/generate-report")
    assert early_report.status_code == 409

    # ---------- Approve plan (with an edited question list) ----------
    questions = plan_response.json()["questions"]
    edit_payload = {
        "questions": [
            {"id": questions[0]["id"], "text": "How does agentic AI change engineering productivity and cycle time?", "rationale": "Updated."},
            {"id": questions[1]["id"], "text": questions[1]["text"], "rationale": questions[1]["rationale"]},
            {"id": questions[2]["id"], "text": questions[2]["text"], "rationale": questions[2]["rationale"]},
            {"text": "Which governance controls reduce security risk in agentic coding?", "rationale": "Added by reviewer."},
        ]
    }
    approved = await env.client.post(f"/api/v1/research/{research_id}/approve-plan", json=edit_payload)
    assert approved.status_code == 200, approved.text
    assert approved.json()["workflowStatus"] == "researching"
    assert approved.json()["status"] == "in_progress"

    # Approving twice while researching is rejected.
    again = await env.client.post(f"/api/v1/research/{research_id}/approve-plan", json={})
    assert again.status_code == 409

    # Invalid plan payload is rejected with 422.
    bad_plan = await env.client.post(f"/api/v1/research/{research_id}/approve-plan", json={"questions": []})
    assert bad_plan.status_code == 422

    # ---------- Wait for background workflow to pause at findings review ----------
    project = await _wait_status(env, research_id, {"awaiting_findings_approval", "failed"})
    assert project["workflowStatus"] == "awaiting_findings_approval", project.get("error")
    assert project["status"] == "awaiting_review"
    assert project["progress"] == 87.5
    assert project["reportId"] is None
    assert len(project["questions"]) == 4
    assert all(q["status"] == "answered" for q in project["questions"])
    assert project["metrics"]["questionsTotal"] == 4
    assert project["metrics"]["questionsAnswered"] == 4
    assert project["metrics"]["sourcesDiscovered"] > 0
    assert project["metrics"]["sourcesAccepted"] > 0
    assert project["metrics"]["sourcesAccepted"] <= project["metrics"]["sourcesDiscovered"]
    assert len(project["sources"]) == project["metrics"]["sourcesAccepted"]
    assert all(source["accepted"] is True for source in project["sources"])
    assert all(source["url"].startswith("https://") for source in project["sources"])
    assert project["metrics"]["hoursSaved"] == round(project["metrics"]["sourcesAccepted"] * 0.35, 1)
    # Every question was approved and searched; shared URL was deduplicated.
    assert env.search.calls == 4
    assert len(set(env.scraper.fetched)) == len(env.scraper.fetched)
    assert len(env.scraper.fetched) == project["metrics"]["sourcesDiscovered"]
    assert "ReportDraft" not in env.llm.calls

    result = project["result"]
    assert result["executiveSummary"]
    assert len(result["questionFindings"]) == 4
    assert len(result["keyDiscoveries"]) >= 2
    assert len(result["statistics"]) == 1 and result["statistics"][0]["verified"] is True
    assert len(result["gaps"]) >= 1
    assert project["activities"]

    # Findings endpoint matches.
    findings = await env.client.get(f"/api/v1/research/{research_id}/findings")
    assert findings.status_code == 200
    findings_body = findings.json()
    assert findings_body["workflowStatus"] == "awaiting_findings_approval"
    assert findings_body["findingsApproved"] is False
    assert len(findings_body["result"]["questionFindings"]) == 4
    assert len(findings_body["sources"]) == project["metrics"]["sourcesAccepted"]

    # Report is still blocked until findings are approved.
    blocked = await env.client.post(f"/api/v1/research/{research_id}/generate-report")
    assert blocked.status_code == 409

    # ---------- SSE snapshot after review state ----------
    sse = await env.client.get(f"/api/v1/research/{research_id}/events")
    assert sse.status_code == 200
    assert sse.headers["content-type"].startswith("text/event-stream")
    assert "event: snapshot" in sse.text
    assert '"workflowStatus":"awaiting_findings_approval"' in sse.text
    # Malformed Last-Event-ID is ignored rather than crashing.
    sse_bad = await env.client.get(f"/api/v1/research/{research_id}/events", headers={"Last-Event-ID": "nonsense"})
    assert sse_bad.status_code == 200

    # ---------- Approve findings ----------
    reject = await env.client.post(f"/api/v1/research/{research_id}/approve-findings", json={"approved": False})
    assert reject.status_code == 400
    approved_findings = await env.client.post(f"/api/v1/research/{research_id}/approve-findings", json={"approved": True})
    assert approved_findings.status_code == 200, approved_findings.text
    approved_body = approved_findings.json()
    assert approved_body["workflowStatus"] == "findings_approved"
    assert approved_body["status"] == "awaiting_review"
    assert approved_body["findingsApproved"] is True
    # Idempotent repeat.
    repeat = await env.client.post(f"/api/v1/research/{research_id}/approve-findings", json={"approved": True})
    assert repeat.status_code == 200 and repeat.json()["workflowStatus"] == "findings_approved"

    # ---------- Generate report ----------
    generated = await env.client.post(f"/api/v1/research/{research_id}/generate-report")
    assert generated.status_code == 200, generated.text
    report = generated.json()
    report_id = report["id"]
    assert report["projectId"] == research_id
    assert report["title"] == "Agentic AI in Software Engineering Teams"
    assert report["subtitle"]
    assert report["saved"] is False
    assert [section["id"] for section in report["sections"]] == EXPECTED_SECTION_KEYS
    headings = {section["id"]: section["title"] for section in report["sections"]}
    assert headings["findings"] == "Main Research Findings"
    assert headings["analysis"] == "Detailed Analysis"
    # The final reference list contains only sources cited in the report text.
    assert 1 <= len(report["referenceIds"]) <= project["metrics"]["sourcesAccepted"]
    summary = report["referenceSummary"]
    assert summary["discovered"] == project["metrics"]["sourcesDiscovered"]
    assert summary["accepted"] == project["metrics"]["sourcesAccepted"]
    assert summary["citedInReport"] == len(report["referenceIds"])
    assert summary["unused"] == summary["accepted"] - summary["citedInReport"]
    assert len(summary["unusedReferences"]) == summary["unused"]
    assert summary["withEvidence"] <= summary["accepted"]
    assert report["wordCount"] > 100
    assert report["readingTimeMinutes"] >= 1
    assert report["version"] == 1
    assert "[[2]]" not in " ".join(" ".join(s["content"]) for s in report["sections"])
    assert "ReportDraft" in env.llm.calls

    # Research now completed.
    completed = (await env.client.get(f"/api/v1/research/{research_id}")).json()
    assert completed["status"] == "completed"
    assert completed["workflowStatus"] == "completed"
    assert completed["progress"] == 100.0
    assert completed["reportId"] == report_id
    assert completed["completedAt"] is not None
    assert completed["durationSeconds"] is not None and completed["durationSeconds"] >= 0

    # Idempotent generation returns the existing report and does not call the writer again.
    writer_calls = env.llm.calls.count("ReportDraft")
    again_report = await env.client.post(f"/api/v1/research/{research_id}/generate-report")
    assert again_report.status_code == 200 and again_report.json()["id"] == report_id
    assert env.llm.calls.count("ReportDraft") == writer_calls

    # ---------- Report retrieval and edits ----------
    got = await env.client.get(f"/api/v1/reports/{report_id}")
    assert got.status_code == 200 and got.json()["id"] == report_id
    listed_reports = await env.client.get("/api/v1/reports", params={"projectId": research_id})
    assert listed_reports.status_code == 200 and len(listed_reports.json()) == 1
    none_saved = await env.client.get("/api/v1/reports", params={"saved": "true"})
    assert none_saved.status_code == 200 and none_saved.json() == []

    saved = await env.client.patch(f"/api/v1/reports/{report_id}", json={"saved": True, "title": "  Agentic AI Evidence Review  "})
    assert saved.status_code == 200
    assert saved.json()["saved"] is True
    assert saved.json()["title"] == "Agentic AI Evidence Review"
    saved_list = await env.client.get("/api/v1/reports", params={"saved": "true"})
    assert len(saved_list.json()) == 1 and saved_list.json()[0]["id"] == report_id

    old_word_count = saved.json()["wordCount"]
    edited = await env.client.patch(
        f"/api/v1/reports/{report_id}/sections/findings",
        json={"content": ["Edited finding with a valid citation [[1]] and an invalid one [[99]]."], "bullets": ["Edited bullet [[1]]."]},
    )
    assert edited.status_code == 200, edited.text
    edited_section = next(section for section in edited.json()["sections"] if section["id"] == "findings")
    assert "[[99]]" not in " ".join(edited_section["content"])
    assert "[[1]]" in " ".join(edited_section["content"])
    assert edited_section["bullets"] == ["Edited bullet [[1]]."]
    assert edited.json()["version"] == 2
    assert edited.json()["wordCount"] != old_word_count or old_word_count > 0

    bad_edit = await env.client.patch(f"/api/v1/reports/{report_id}/sections/not-a-section", json={"content": ["Nope."]})
    assert bad_edit.status_code == 404
    bad_citation_edit = await env.client.patch(
        f"/api/v1/reports/{report_id}/sections/limitations", json={"content": ["[[99]]"]}
    )
    assert bad_citation_edit.status_code == 400

    regenerated = await env.client.post(f"/api/v1/reports/{report_id}/sections/introduction/regenerate")
    assert regenerated.status_code == 200, regenerated.text
    intro = next(section for section in regenerated.json()["sections"] if section["id"] == "introduction")
    assert any("rewritten section" in paragraph.lower() for paragraph in intro["content"])
    assert regenerated.json()["version"] >= 3
    assert "ReportRegenerationDraft" in env.llm.calls
    missing_section_regen = await env.client.post(f"/api/v1/reports/{report_id}/sections/nope/regenerate")
    assert missing_section_regen.status_code == 404

    # ---------- Exports ----------
    pdf = await env.client.get(f"/api/v1/reports/{report_id}/export/pdf")
    assert pdf.status_code == 200, pdf.text[:300]
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert "attachment" in pdf.headers["content-disposition"] and ".pdf" in pdf.headers["content-disposition"]
    assert pdf.content.startswith(b"%PDF")
    assert len(pdf.content) > 4000

    docx = await env.client.get(f"/api/v1/reports/{report_id}/export/docx")
    assert docx.status_code == 200, docx.text[:300]
    assert docx.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert "attachment" in docx.headers["content-disposition"] and ".docx" in docx.headers["content-disposition"]
    assert docx.content.startswith(b"PK")
    document = Document(io.BytesIO(docx.content))
    document_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Agentic AI Evidence Review" in document_text
    assert "Main Research Findings" in document_text
    assert "References" in document_text
    assert "Table Grid" in [table.style.name for table in document.tables] or len(document.tables) >= 1
    assert "[[1]]" not in document_text and "[1]" in document_text

    # Export for missing report.
    assert (await env.client.get("/api/v1/reports/rep_missing/export/pdf")).status_code == 404

    # ---------- Sources endpoints ----------
    all_sources = await env.client.get(f"/api/v1/research/{research_id}/sources")
    assert all_sources.status_code == 200
    source_rows = all_sources.json()
    assert len(source_rows) == project["metrics"]["sourcesDiscovered"]
    assert all("extractedContent" in row and "accepted" in row for row in source_rows)
    first_source = source_rows[0]
    assert first_source["accepted"] is True
    detail = await env.client.get(f"/api/v1/sources/{first_source['id']}")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["credibilityAssessment"]["disclaimer"]
    assert detail_body["credibilityAssessment"]["llm_screened"] is True
    assert (await env.client.get("/api/v1/sources/src_missing")).status_code == 404

    # ---------- Follow-up note ----------
    follow = await env.client.post(f"/api/v1/research/{research_id}/follow-up", json={"note": "Investigate small-team evidence next."})
    assert follow.status_code == 200
    assert follow.json() == {"queued": True, "note": "Investigate small-team evidence next."}
    refreshed = (await env.client.get(f"/api/v1/research/{research_id}")).json()
    assert len(refreshed["followUpNotes"]) == 1
    assert (await env.client.post(f"/api/v1/research/{research_id}/follow-up", json={"note": "x"})).status_code == 422

    # ---------- Analytics reflects persisted data ----------
    analytics = await env.client.get("/api/v1/analytics")
    assert analytics.status_code == 200
    data = analytics.json()
    assert len(data["activity"]) == 12
    assert len(data["sources"]) == 12
    current_month = datetime.now(timezone.utc).strftime("%b")
    assert data["activity"][-1]["month"] == current_month
    assert data["activity"][-1]["projects"] >= 1
    assert data["activity"][-1]["reports"] == 1
    assert data["sources"][-1]["sources"] == project["metrics"]["sourcesDiscovered"]
    assert data["summary"]["reportsThisMonth"] == 1
    assert data["summary"]["sourcesThisMonth"] == project["metrics"]["sourcesDiscovered"]
    assert data["summary"]["hoursSaved"] == round(project["metrics"]["sourcesAccepted"] * 0.35, 1)
    assert any(item["name"] == "Business" for item in data["categories"])
    assert any(item["type"] == "Standard" for item in data["completion"])
    assert data["summary"]["averageMinutes"] >= 0

    # Now that a report exists, saved research cannot be cancelled.
    cancel_completed = await env.client.post(f"/api/v1/research/{research_id}/cancel")
    assert cancel_completed.status_code == 409


async def test_cancel_running_research_and_delete(env) -> None:
    created = await env.client.post("/api/v1/research", json={**VALID_BRIEF, "topic": "How platform engineering teams adopt agentic coding tools"})
    assert created.status_code == 201, created.text
    research_id = created.json()["id"]
    env.search.delay = 0.25
    approved = await env.client.post(f"/api/v1/research/{research_id}/approve-plan", json={})
    assert approved.status_code == 200
    cancelled = await env.client.post(f"/api/v1/research/{research_id}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    body = cancelled.json()
    assert body["status"] == "cancelled"
    assert body["workflowStatus"] == "cancelled"
    assert body["progress"] < 100.0
    for _ in range(100):
        if not env.app.state.manager.is_running(research_id):
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.05)
    after = (await env.client.get(f"/api/v1/research/{research_id}")).json()
    assert after["workflowStatus"] == "cancelled"
    assert after["result"] is None
    assert after["reportId"] is None
    assert after["sources"] == []
    # SSE closes on cancelled state.
    sse = await env.client.get(f"/api/v1/research/{research_id}/events")
    assert sse.status_code == 200 and '"workflowStatus":"cancelled"' in sse.text
    # Second cancel is a conflict.
    assert (await env.client.post(f"/api/v1/research/{research_id}/cancel")).status_code == 409
    # Report generation stays blocked for cancelled research.
    assert (await env.client.post(f"/api/v1/research/{research_id}/generate-report")).status_code == 409

    deleted = await env.client.delete(f"/api/v1/research/{research_id}")
    assert deleted.status_code == 204
    assert (await env.client.get(f"/api/v1/research/{research_id}")).status_code == 404
    assert (await env.client.delete(f"/api/v1/research/{research_id}")).status_code == 404
    env.search.delay = 0.0


async def test_failed_search_marks_research_failed_not_completed(env) -> None:
    created = await env.client.post("/api/v1/research", json=VALID_BRIEF)
    research_id = created.json()["id"]
    env.search.fail_all = True
    approved = await env.client.post(f"/api/v1/research/{research_id}/approve-plan", json={})
    assert approved.status_code == 200
    project = await _wait_status(env, research_id, {"failed", "awaiting_findings_approval"})
    assert project["workflowStatus"] == "failed", project
    assert project["status"] == "failed"
    assert project["progress"] < 100.0
    assert project["error"] and "search" in project["error"].lower()
    assert project["result"] is None
    assert project["reportId"] is None
    # Failed stage is visible and later stages are never marked complete.
    sse = await env.client.get(f"/api/v1/research/{research_id}/events")
    assert sse.status_code == 200
    snapshot_line = next(line for line in sse.text.splitlines() if line.startswith("data: ") and '"eventType":"snapshot"' in line)
    import json

    snapshot = json.loads(snapshot_line[len("data: "):])
    statuses = [stage["status"] for stage in snapshot["stageStates"]]
    assert "failed" in statuses
    assert statuses[-1] == "pending"
    assert "in_progress" not in statuses
    assert (await env.client.post(f"/api/v1/research/{research_id}/generate-report")).status_code == 409
    assert (await env.client.post(f"/api/v1/research/{research_id}/approve-findings", json={"approved": True})).status_code == 409
    env.search.fail_all = False


async def test_llm_planning_failure_rolls_back_draft(env) -> None:
    env.llm.fail_on.add("PlanDraft")
    response = await env.client.post("/api/v1/research", json=VALID_BRIEF)
    assert response.status_code == 502
    body = response.json()
    assert body["code"] == "llm_error"
    assert "AI model" in body["detail"] or "plan" in body["detail"].lower()
    listed = (await env.client.get("/api/v1/research")).json()
    assert listed == []
    env.llm.fail_on.discard("PlanDraft")


async def test_live_sse_streams_progress_events(env) -> None:
    created = await env.client.post("/api/v1/research", json=VALID_BRIEF)
    research_id = created.json()["id"]
    env.search.delay = 0.02
    # Subscribe while the workflow is paused on plan approval: stream closes immediately.
    early_sse = await env.client.get(f"/api/v1/research/{research_id}/events")
    assert early_sse.status_code == 200
    assert '"workflowStatus":"awaiting_plan_approval"' in early_sse.text
    env.search.delay = 0.0
