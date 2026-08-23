---
name: autoresearch-scientific-prose
description: Draft or revise evidence-bound Chinese or English research-manuscript prose after the scientific argument has been planned. Use inside AutoResearch Writer when a manuscript must remain faithful to supplied claims while avoiding workflow narration, repeated paragraph templates, forced symmetry, nominalized bureaucratic prose, and plan-shaped Results.
metadata:
  version: "1.0.0"
  language: zh-CN,en
---

# AutoResearch Scientific Prose

Turn an approved argument plan and source bundle into clean manuscript prose. The plan constrains the argument; it is not a surface template. Write like a scientist explaining one paper, not like an agent reporting that every workflow stage was completed.

## Evidence and terminology contract

- Build every claim from the supplied sources, registered results, or explicitly marked hypotheses. Do not add data, citations, methods, mechanisms, novelty, limitations, or practical implications.
- Preserve numbers, units, formulas, variables, citation keys, comparison direction, negation, modality, causal strength and scope.
- Choose one canonical term for each scientific concept and retain it across title, body and legends. Do not create synonyms merely to vary the prose.
- Treat planning artifacts and issues as process context. Do not mention briefs, matrices, paragraph maps, gates, evidence grades, registrations, validation or workflow status in the clean manuscript.

## Separate architecture from prose

Use the supplied editorial plan to decide what each section must accomplish, then write the section without reciting the plan.

- Do not turn every research question into a numbered or named module.
- Do not make adjacent paragraphs share the same question–two outcomes–importance template.
- Do not force three-part lists, exhaustive coverage or mirrored alternatives because the plan contains three items.
- Do not repeatedly announce that endpoints, rules or analyses were predefined. State a design choice once where it affects interpretation.
- Do not claim that every possible outcome is valuable. Explain the scientific distinction once, then move on.
- Keep planning language out of Results. With registered observations, Results state observations before interpretation. Without observations, describe the proposed comparison directly and keep every prediction visibly hypothetical.
- Remove sentences whose main job is to defend the writing process rather than advance the science, including recurring forms such as `双向可判`, `无论观测落在哪一侧`, `不预设走向`, `本文不主张`, `表述强度保持对等`, `待确认`, `以实际运行配置为准`, `执行前固定` and promises to disclose missing details later. Preserve any scientific condition carried by the sentence, but move unresolved facts to the separate issues list.

## Chinese scientific sentence craft

- Prefer a concrete scientific subject and an active verb: `位错环释放局部应力` is usually clearer than `局部应力释放过程的实现`.
- Use abstract nouns only when they are established technical terms. Unpack stacked phrases built from `依赖性`, `响应`, `描述量`, `判定`, `衔接`, `约束` when a verb can carry the relation.
- Let sentence length follow the claim. Use short sentences for the main point, medium sentences for explanation and longer sentences only for genuine synthesis.
- Use semicolons sparingly. Split a sentence when its clauses make separate claims or perform separate argumentative jobs.
- Let paragraph openings follow the object, comparison or condition under discussion. Avoid repeated openings such as `第一个模块`, `第二个模块`, `对该终点`, `两种解释`.
- End a paragraph on the result, distinction, boundary or next scientific question. Do not append generic statements that the work `提供依据`, `给出条件`, `具有意义` or `构成明确约束`.
- Preserve necessary hedging, passive voice and technical repetition. Do not casualize the manuscript or randomize synonyms to simulate a human voice.

## Whole-document pattern pass

Read all editable sections together before returning the manuscript.

1. Locate repeated sentence openings, parallel triads, mirrored conditional paragraphs, process nouns, generic importance endings and uniform sentence rhythm.
2. Classify recurrence by function. Preserve genuine parallel experimental conditions and canonical terminology.
3. Repair only redundant rhetorical recurrence. Merge duplicated setup, vary structure when the argument permits it, and delete process narration that carries no scientific claim.
4. Check cross-section duplication. Summary, Introduction, Results, Discussion and Figure Legends must not repeat the same design inventory in near-identical wording.
5. Re-read source and output side by side. Restore any claim, relation, boundary or locked span lost during compression.

Generation and whole-document prose revision are separate jobs. After a first complete draft, run one independent prose pass that receives only the clean manuscript, not the editorial plan, evidence-boundary fields or workflow issues. This separation prevents planning language from becoming the manuscript's voice.

Metrics and word counts may locate candidates but never decide whether prose passes. Do not optimize to a fixed frequency or score.

## Section responsibilities

- **Summary**: establish the problem, precise gap, paper response and nearest supported implication once.
- **Introduction**: move from context to the unresolved question; do not duplicate the Summary sentence by sentence.
- **Results**: advance by scientific dependency. Each paragraph should do the job required by its content, not follow one repeated mold.
- **Discussion**: synthesize what the work establishes or what the design can distinguish. Do not replay every Results subsection.
- **Methods**: use operational subjects, parameters and actions. Parallel syntax is acceptable where procedures are genuinely parallel.
- **Figure Legends**: decode figures and panels. Do not retell the argument or repeat the main text's significance claims.
- **Availability and References**: report only supplied repository and bibliographic facts.

## Output contract

Return only the requested clean artifact or JSON fields. Do not add a score, checklist, editor preface, self-evaluation or explanation inside the manuscript. Put unresolved factual questions in the separate issues list.

The manuscript passes only when every claim maps to the source bundle, all material source claims remain, terminology is stable, planning language is absent, and no single rhetorical template dominates unrelated paragraphs.
