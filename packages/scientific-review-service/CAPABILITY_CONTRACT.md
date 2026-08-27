# Scientific Review Service Capability Contract

## Product outcome

- Primary users: AutoResearch Writer Agent, the existing backend, and local research operators.
- Supported journeys: generate a source-bound scientific review, compare an existing candidate with a designated baseline, and query persisted run status.
- Non-goals: literature acquisition, arbitrary file access, publication, human peer review, durable distributed queueing, or restart-resume of an in-flight provider call.
- Deployment scope: dedicated Python 3.12 environment, local/inner-network HTTP, project folders mounted under one configured root.
- Highest reachable risk: D4 durable collaborator with high-cost model calls but no publication side effect.

## Mode routing

| Journey | Mode | Control | Success | Blocked condition |
|---|---|---|---|---|
| context_only | D2 | C2 | versioned working memory persisted | missing corpus, provider failure, or invalid source IDs |
| generate_only | D4 | C2 | validated candidate and receipt persisted | missing corpus, provider failure, or quality gate failure |
| generate_and_compare | D4 | C2 | candidate passes before baseline comparison begins | generation failure or missing baseline |
| compare_only | D1/D4 | C1/C2 | existing candidate and baseline comparison persisted | candidate/baseline missing |

## Authority split

| Decision/action | Model | Deterministic code | Human |
|---|---|---|---|
| Derive temporary research context, plan, and synthesize prose | yes | validates request, source IDs, citations, numbers, context identity | optional content review |
| Select project or server file | no | project ID and normalized relative path containment | mounts project root |
| Mark run completed | no | only after artifacts and gates pass | no |
| Publish or submit | no | unsupported | separate H3 workflow |

## State and evidence

- States: pending, running, completed, failed. A completed `context_only` run is a start artifact, not a completed manuscript.
- Evidence: corpus/context/manuscript hashes, source map, quality report, redacted model-stage receipts, comparison report, audit events.
- Context memory: generated from topic plus corpus, reconstructible and versioned; it grants no authority and is never selected from a domain registry.
- Idempotency: scoped by project and includes topic, objective, language, audience, constraints and paths; reuse with changed inputs is rejected.
- Provider health: offline, configured_not_probed, healthy after a successful model-backed run, or last_run_failed.
- Recovery: completed/failed records and checkpoints persist; an in-flight call is not automatically resumed after process loss.

## Acceptance

- Offline fake-model tests cover success, failure, malformed paths, duplicate/conflicting keys, HTTP and CLI.
- The wheel must install in a clean environment without LangGraph.
- A bounded live HTTP run must prove the installed service reaches the managed provider.
- Raw credentials, prompts and model responses must not enter the package, logs or evidence.
