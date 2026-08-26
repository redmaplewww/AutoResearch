# Nature-style preflight

- mode: `nature-article`
- checked manuscript: `MANUSCRIPT_DRAFT.md`
- result: `0 errors / 0 warnings / 5 notes`
- upstream skill commit: `878fb404593d082084f9ef3999e69af0c54c45b7`
- execution deviation: the upstream Python files contain a leading `\` line; the check stripped that single line in memory and did not modify the installed skill.

## Notes

1. Crystallographic directions such as `[100]`, `[110]`, and `[111]` are heuristically reported as bracket citations.
2. Author Contributions is not present.
3. Competing Interests is not present.
4. Funding Statement is not present.
5. Final Nature citation styling remains a submission-stage task.

The bundled English tokenizer does not provide a meaningful Chinese word count or sentence-rhythm score, so those metrics are not used as Chinese-prose acceptance evidence.
