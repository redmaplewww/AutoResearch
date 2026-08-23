# AR-006 GLM + Nature writing evidence

Date: 2026-08-23 (Asia/Shanghai)

## Scope

This evidence covers the managed GLM boundary, the pinned Nature Article Writer dependency, the retained idea-to-manuscript workflow, the metal ductile-damage pilot, and deterministic writing acceptance. It does not claim that real molecular-dynamics observations exist or that the manuscript is submission-ready.

## Dependency evidence

- Managed model reported by `autoresearch doctor`: provider `openai-compatible`, model `glm-5.2`; key and base URL were reported only as configured booleans.
- Nature skill source: `tristanmanchester/agent-skills/nature-article-writer`.
- Pinned commit: `878fb404593d082084f9ef3999e69af0c54c45b7`.
- Skill version: `2.0.0`.
- Runtime package digest: `5c415ba24e6258ff5d0094622afcf017e3b7ac1ba6584bb888274362f01ceb63`.
- Upstream repository declares no license; the repository therefore stores only provenance and selected file hashes, not the third-party skill text.

## Real managed-GLM journey

Command boundary: `autoresearch run` with project `md-metal-ductile-damage-pilot`, idea `分子动力学中的金属韧性损伤机理分析`, and two DOI/OpenAlex seed records.

- Run ID: `run_4d6be77cd6b04c0f`.
- Scope: GLM produced eight scholarly search queries and a structured research decomposition.
- Literature: 2 paper records and 2 abstract-level reading cards.
- Innovation: GLM produced 3 hypothesis candidates with differentiators and falsification tests; event model was `glm-5.2`.
- Reviewer result: `blocked`, reason `required work and result lineage are not closed loop`.
- This blocked result is expected because no real MD execution input was registered.

## Real writing journey

The first long-form response was rejected with `ValidationError`; common GLM JSON shapes were normalized without modifying prose. A second response passed the bundle contract but was rejected by deterministic content validation. The service now records safe failure reasons and permits one bounded GLM repair. Failed generations did not overwrite the previous manuscript.

Accepted artifacts:

- Initial Nature bundle manuscript: `manuscript_e5a09045d2a84be3`.
- Clean GLM/Nature revision: `manuscript_31c78e1dc6ef4e2e`.
- Current manuscript with Figure Legends: `manuscript_01fc869ac81b489c`.
- Initial writing receipt: `writing_receipt_1cffc2ec307a4862`.
- Figure Legends receipt: `writing_receipt_64bdf124cf314c99`.
- Stored workflow artifacts: manuscript brief, editorial blueprint, figure-claim matrix, paragraph map, issues-to-confirm, clean manuscript, revision history and figure legends.

The clean manuscript uses the two supplied `paper_*` identifiers only. Project-state warnings, placeholders and unresolved parameters are retained in `ISSUES_TO_CONFIRM.md`; the Results section is organized around mechanism predictions, competing explanations and discriminating result patterns rather than invented observations.

## Nature preflight

The pinned upstream `nature_preflight.py` and `prose_metrics.py` each contain a leading backslash line that makes direct Python execution invalid. The check removed only that first line in memory; installed files and repository hashes were not changed.

Final preflight result:

- errors: 0
- warnings: 0
- notes: 5

Notes cover crystallographic directions misread as bracket citations, missing author contributions, competing interests, funding statement, and final citation styling. The English tokenizer's Chinese word and rhythm metrics are not used as quality evidence.

## Automated verification snapshot

- Ruff: passed.
- Pytest with warnings as errors: 30 passed.
- Skill loader tests cover successful pinned loading and checksum mismatch failure.
- Workflow tests cover GLM-generated Nature sections, revision, no synthetic result claim, and Figure Legends completion.
- Doctor: five agents; managed `glm-5.2`; Nature skill available with the pinned commit and digest.
- Root Project-to-Act validation: valid, zero issues.
- Pilot Project-to-Act validation: valid, zero issues.
- `node .ai-team/check.mjs --base main`: valid.
- JSON/YAML parse, `git diff --check`, manuscript forbidden-phrase scan and `.env.local` ignore check: passed.

## Boundaries

- The two papers are real bibliographic records with DOI metadata, but only abstracts were used; no full-text novelty audit is claimed.
- No real MD trajectory or checksum-bound trajectory summary was supplied in this run.
- The manuscript is a substantive research-design paper, not a paper containing observed material results.
- Raw prompts, raw model responses and credentials are not committed.
