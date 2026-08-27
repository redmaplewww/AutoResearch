# AutoResearch Scientific Review Service

This package runs the evidence-governed scientific-review writer independently from the
AutoResearch LangGraph backend. It preserves the same `/review-runs` contract, project-folder
artifacts, SQLite run records, citation/number/context gates, scientific-review skill and managed
LLM adapter.

Install this wheel in a dedicated Python virtual environment. Do not co-install it with the
full AutoResearch distribution: the standalone wheel vendors the validated minimum
`autoresearch` review core, and the two deployments are intended to communicate over HTTP.

## Install

    py -3.12 -m venv .venv
    .venv\Scripts\python.exe -m pip install autoresearch_scientific_review-0.2.0-py3-none-any.whl

Configure the model through managed environment variables (`LLM_PROVIDER`, `LLM_API_KEY`,
`LLM_BASE_URL`, `LLM_MODEL`). Do not put credentials in command arguments or tracked files.

## Configure storage

    set AUTORESEARCH_REVIEW_PROJECTS_DIR=F:\research\paper-projects
    set AUTORESEARCH_REVIEW_DB_PATH=F:\research\var\scientific-review.sqlite3

Every request uses a project ID plus normalized paths relative to that project. Absolute paths,
backslashes, empty path segments and `..` are rejected.

## Run

    autoresearch-review-service doctor
    autoresearch-review-service serve --host 127.0.0.1 --port 8020

    curl -X POST http://127.0.0.1:8020/review-runs ^
      -H "Content-Type: application/json" ^
      -d "{\"project_id\":\"example-review-project\",\"topic\":\"A new research topic\",\"mode\":\"generate_only\",\"idempotency_key\":\"review-generate-20260827\"}"

The service builds `ResearchContextMemory` from each request and its corpus. That memory holds
the current question, terminology, comparison axes and headings; it is not a domain plugin and
does not control tools or permissions. A new field starts through the same request without a
domain installation or switch. Use `"mode":"context_only"` to persist this start artifact before
paying for full drafting; use `generate_only` or `generate_and_compare` for a manuscript.

## Original-backend integration

Set `AUTORESEARCH_REVIEW_SERVICE_URL=http://127.0.0.1:8020` on the original AutoResearch
backend. Its Writer Agent remains the business entry and proxies the same typed request to this
service. Leave the variable unset to retain the in-process implementation.

The current service is synchronous and persisted. It does not claim a durable queue, streaming
progress, or automatic recovery of an in-flight provider request after process termination.
