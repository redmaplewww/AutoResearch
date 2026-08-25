# AutoResearch Scientific Review Service

This package runs the evidence-governed scientific-review writer independently from the
AutoResearch LangGraph backend. It preserves the same `/review-runs` contract, project-folder
artifacts, SQLite run records, citation/number/topic gates, scientific-review skill and managed
LLM adapter.

Install this wheel in a dedicated Python virtual environment. Do not co-install it with the
full AutoResearch distribution: the standalone wheel vendors the validated minimum
`autoresearch` review core, and the two deployments are intended to communicate over HTTP.

## Install

    py -3.12 -m venv .venv
    .venv\Scripts\python.exe -m pip install autoresearch_scientific_review-0.1.0-py3-none-any.whl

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
      -d "{\"project_id\":\"md-metal-ductile-fracture-review\",\"mode\":\"compare_only\",\"idempotency_key\":\"review-compare-20260825\"}"

## Original-backend integration

Set `AUTORESEARCH_REVIEW_SERVICE_URL=http://127.0.0.1:8020` on the original AutoResearch
backend. Its Writer Agent remains the business entry and proxies the same typed request to this
service. Leave the variable unset to retain the in-process implementation.

The current service is synchronous and persisted. It does not claim a durable queue, streaming
progress, or automatic recovery of an in-flight provider request after process termination.
