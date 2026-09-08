---
name: autoresearch-scientific-review
description: Plan, draft, and revise evidence-bound Chinese scientific review articles from a governed literature corpus. Use inside AutoResearch Writer for literature reviews and state-of-the-art syntheses; do not use for primary-research Results papers or unsupported narrative generation.
metadata:
  version: "2.0.0"
  language: zh-CN
---

# AutoResearch Scientific Review

Write a review as an argument across studies, not as a list of paper summaries and not as a primary-research article.

## Evidence contract

- Use only the supplied source records. Attach a source ID to every literature-derived mechanism, comparison, number, attribution, scope statement and research gap.
- Distinguish a reported finding, a cross-source synthesis and an author-proposed research direction. Never turn a synthesis into a new observation.
- Preserve the evidence level. Abstract-only records support bounded mechanism synthesis but not detailed appraisal of convergence, statistics, parameter fitting or reproducibility.
- Do not infer a mechanism merely because two papers mention adjacent phenomena. State the missing link when the corpus does not establish it.
- Use one canonical term per concept. Obtain that identity from the run's research context memory, not from a built-in field glossary.

## Review architecture

Choose one central explanatory line before drafting. Treat the run's research context memory as revisable working memory: it proposes the question, concepts, comparison axes and headings, but it never grants permissions or controls the workflow. Do not make the table of contents a flat inventory of every keyword.

Each main paragraph should normally:

1. state a synthesis claim or a precise comparison;
2. bring two or more sources into relation where the corpus permits it;
3. explain whether their results agree, differ by material or condition, or remain incomparable;
4. end on the scientific consequence or the next unresolved link.

Vary this structure when the content requires a definition, a single decisive study, a method boundary or a compact transition. Do not repeat one paragraph mold mechanically.

## Content priorities

- Use the context memory's comparison axes to decide which studies can be compared and which remain incommensurable.
- Explain relations among mechanisms, conditions, observations and interpretations only to the extent established by the corpus.
- Define what changes across scale, population, setting, method or time when those axes matter to the topic.
- Research gaps must follow from contradictions, missing conditions or missing links in the corpus. Do not add fashionable topics without evidence.

## Chinese prose

- Prefer concrete scientific subjects and verbs. Keep sentence length proportional to the relation being explained.
- Use citations at the end of the claim they support. Avoid attaching the same citation cluster to every clause.
- Avoid process narration, evidence-governance jargon, defensive repetition, ceremonial significance statements and exhaustive triads.
- Put the evidence boundary once in the scope section and once in a short end note. Do not make every paragraph apologize for abstract-level evidence.
- Do not use headings such as `Results` or write planned experiments as observed findings.

## Whole-document pass

Read the complete draft after generation. Check the central line, cross-section duplication, citation placement, paragraph endings, terminology and the separation between reported findings, synthesis and open questions. Preserve every supported claim and citation while removing redundant setup and generic conclusions.

Return only the requested JSON or clean manuscript. Do not add a quality score, editor preface, prompt discussion or checklist inside the review.
