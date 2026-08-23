# Current Task

- ID: `AR-010`
- Title: `Generate an internal-Agent ductile-fracture review and compare it with the fixed STORM baseline`
- Status: `done`
- Owner: `Codex`
- Next owner: `User / materials-domain reviewer`

## Goal

让 AutoResearch 内部 Writer 在与 AR-007 完全相同的 21 条公开摘要语料上，使用受管 `glm-5.2` 生成一篇中文《分子动力学中金属韧性断裂》综述；生成阶段不得读取 STORM 基准正文。完成后，以用户指定的 `paper-projects/md-metal-ductile-fracture-review/05_writing/MANUSCRIPT_REVIEW.md` 为唯一基准，检查候选稿在研究聚焦、跨文献综合、证据校准、结构、中文学术表达和研究空白提炼上的质量差距。

## Acceptance scenarios

- [x] 从 AR-007 创建隔离完整分支，保留固定 21 条摘要语料和用户指定基准稿。
- [x] Writer 增加 scientific-review 体裁路径，不新增第六个业务 Agent，也不把综述强制套为原始研究论文。
- [x] 新增项目内 `autoresearch-scientific-review` skill 并通过 skill-creator 校验。
- [x] 受管 `glm-5.2` 在不接触基准正文的条件下完成规划、综述正文和全稿修订，保存脱敏 receipt。
- [x] 候选稿引用只来自 21 条固定摘要，未知来源、来源外数字、占位符和模型过程话术 fail closed。
- [x] 使用用户指定绝对路径的基准稿完成确定性指标与盲化编辑评估，保存 Markdown/JSON 差距报告。
- [x] 全量测试、Ruff、doctor、Project-to-Act、repo-task-sync、diff 与秘密检查通过。

## Invariants

- 基准稿只在候选稿落盘并通过引用校验后进入比较阶段，绝不进入生成 prompt。
- 所有文献事实只来自固定 21 条公开摘要；摘要级综述不冒充全文系统综述或投稿级稿件。
- 科学正文由受管 GLM 生成；Codex 不手工改写候选稿来制造质量优势。
- 仍恰好五个业务 Agent；review writer 是 Writer Agent 的体裁服务。
- 不提交密钥、原始 prompt/response、第三方仓库、受限全文或 synthetic 材料结果。

## Decisions

- 不使用 `nature-article-writer` 作为综述模板；新增窄范围 review skill，解决原始研究/综述体裁错位。
- 与基准使用同一 corpus 和同一 `glm-5.2`，把语料与模型差异降到最低；比较主要反映工作流与写作架构。
- 模型写作时使用稳定 `R01`–`R21` 来源 ID，落盘前确定性转换为数字引用。
- 比较报告同时给出可复核文本指标和盲化 GLM 编辑判断；后者明确标记为模型评估，不冒充人工同行评议。

## Completed

- 已确认用户指定基准稿存在，AR-007 工作树干净，基准项目包含 21 条公开摘要和脱敏 receipt。
- 已创建 `codex/ar-010-agent-review-comparison` 隔离 worktree/分支。
- 已通过 `llm-api-config` 注入 `glm` 配置；`.env.local` 被 Git 忽略且凭据未显示。
- 内部 Writer 完成 6,303 中文字符候选稿，141 次引用覆盖 21/21 来源；全部 grounding/主题/占位/秘密门禁通过。
- 与用户指定原始绝对路径基准完成精确 SHA-256 比较；盲化六维编辑评估为候选 4 胜、基准 1 胜、1 平。
- 发现并修复长文 `max_tokens`、GLM JSON 外壳、组合 R 引用、晶向误判、等值单位换算和比较 thinking 空内容问题。

## Pending

- 用户/材料领域专家进行内容审阅；全文 locator、专家签署和投稿级 G8/G9 仍不在本分支验收范围内。

## Next step

用户先审阅 `MANUSCRIPT_REVIEW_AGENT.md` 与 `REVIEW_COMPARISON.md`；如升级投稿稿，导入授权全文并补逐 claim locator 与专家复核。

## Verification

- [x] review skill `quick_validate.py`：valid
- [x] Ruff：pass
- [x] pytest warnings-as-errors：44 passed
- [x] 真实 `glm-5.2` review generation and exact-baseline comparison：completed
- [x] doctor：ok；5 agents；scientific review skill available
- [x] 根与论文 Project-to-Act validate：zero issues
- [x] `node .ai-team/check.mjs --base codex/ar-007-storm-glm-review`：valid
- [x] `git diff --check` 与 tracked secret scan：pass

## Handoff note

- From: `Codex`
- To: `User / materials-domain reviewer`
- Summary: 内部 Writer 综述、真实 GLM 测试、指定基准盲评和质量差距报告已完成；仍是公开摘要级内部稿。
