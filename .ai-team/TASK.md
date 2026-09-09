# Current Task

- ID: `AR-016`
- Title: `Domain understanding from bulk paper reading, solidified into R&D workflow and experience library`
- Status: `done`
- Owner: `Codex`
- Next owner: `user/team`

## Goal

让 AI 通过大量阅读论文建立领域理解：逐篇解析论文结构，抽取实现路径、推理路径和研究路径；跨论文聚合固化为领域研发工作流（playbook），并把高频可复用做法沉淀为经验库候选。实现为确定性治理下的 `DomainUnderstandingService` 服务，不新增第六个业务 Agent。

## Acceptance scenarios

- [x] V2 API 支持批量论文路径分析：`POST /api/v1/projects/{id}/domain/analyses`，逐篇产出结构章节、实现路径、推理路径、研究路径、领域术语与可复用做法，全部带 locator 与证据。
- [x] 输出 fail-closed：页码 locator 必须命中真实 `[Page N]`；路径缺失或 locator 无效时该篇失败不阻断其他论文；无 LLM 时返回 503，不生成模板替代品。
- [x] 已分析论文重复提交时复用既有分析（增量支持大规模批读）。
- [x] `POST /api/v1/projects/{id}/domain/playbook` 聚合全部路径分析：固定研究阶段词表排序的领域研发工作流（频次/占比/代表动作/LLM 阶段指导）、做法频次、领域术语、诚实 caveats。
- [x] 出现于 ≥2 篇论文的做法自动登记为经验库候选（`ExperienceRecord`，promoted=False），重复聚合时按做法去重并保留递归次数，晋级仍走审核+人工双批准。
- [x] playbook 与逐篇分析写入 Wiki（papers/knowledge 分区），两级检索可命中；聚合在无 LLM 时降级为纯确定性输出。
- [x] 新增 4 个离线单测（fail-closed、503、固化与去重、确定性降级）；全仓 64 tests 与 Ruff 通过；真实 GLM 2 篇论文 live 旅程通过。

## Invariants

- 保持恰好五个业务 Agent；领域理解是 paper_reader 能力域内的服务，不是新 Agent。
- 路径抽取只由受管 LLM 完成且只基于所供文本；locator 必须可定位；不使用模型外部知识。
- 聚合统计完全确定性；LLM 只做摘要/指导增强，失败即降级，不阻塞固化。
- 经验候选永不自动晋级；≥2 篇印证才登记；工作流模板不自动改写系统策略。
- 不提交密钥、全文论文或原始模型输出到仓库。

## Decisions

- 新建 `src/autoresearch/domain_understanding.py` 服务，挂接在 `WorkbenchService` 之后（`application.domain`），复用其 run/idempotency/error 语义。
- 研究路径使用固定阶段词表（problem_definition…reporting）+同义词归一，保证跨论文可聚合排序；非词表阶段保留 slug 并按频次排序在词表之后。
- 逐篇分析存 `papers` 分区（与阅读卡同级），playbook 存 `knowledge` 分区；不做跨分区图边，靠分区检索发现。
- 经验沉淀复用既有 `ExperienceService`（experiences 分区），去重键为 technique 归一文本。

## Completed

- 合并 `codex/ar-013-contextual-domain-memory` 到 main（快进线，含 AR-010–AR-015 全部 V2 能力；60 tests 基线，merge commit `6d87cd8`）。
- 实现 `DomainUnderstandingService`（analyze_papers/list_analyses/create_playbook/latest_playbook）。
- 新契约 `DomainAnalysisCreate`/`PlaybookCreate`；新端点 4 个（domain/analyses GET+POST、domain/playbook GET+POST）。
- 新增 `tests/test_domain_understanding.py` 4 个用例；全仓 64 tests 通过，Ruff 通过。
- 真实 glm-5.2 live 验证：2 篇论文批量路径分析 + playbook 固化（8 阶段工作流、LLM 阶段指导、诚实 caveats），知识库检索命中 playbook 与逐篇分析。
- 真实语料批读验收（E-DOMAIN-002）：37 篇用户 PDF（35 篇全文解析成功，1 篇超 25MB、1 篇无文字层被拒）+ 网络检索补充 12 篇（OpenAlex/Crossref/S2 命中 58 篇、客户端按标题去重），共 47 篇分析；playbook v5 固化，分层 LLM 做法归并出跨论文高频模式（最高 15 篇共有的交叉验证），16 条经验候选（promoted=False）。
- 修复聚合缺陷：阶段/做法频次改为按“出现该阶段的论文数”去重（share ≤100%）；做法归并升级为分层分块（50 条/批）+ 批间标签合并，单批失败仅该批降级确定性；新增 1 个单测覆盖重措辞合并，全仓 65 tests 通过。

## Pending

- 跨版本经验候选语义去重（当前 exact-text，v4/v5 两轮分组的规范标签不同会累积近重复候选）。
- 分组归并质量仍有余量（语义相近的组未完全合并，宁分勿错）。
- 章节级结构解析依赖全文 PDF（当前摘要级 locator=abstract；全文带 `[Page N]` 时已支持页码定位）。
- playbook 工作流模板与 ExecutionService 工作包实例化的直接衔接。

## Next step

用户在更大语料上验收领域理解质量；如需前端入口，在 V2 工作台增加领域理解页并复用 `/api/v1` 合同。

## Verification

- [x] `py -3.12 -m ruff check src tests`
- [x] `PYTHONPATH=src py -3.12 -m pytest -W error -q`（64 passed）
- [x] Real GLM live journey: batch path analysis + playbook solidification + knowledge search
- [x] `node .ai-team/check.mjs --base 6d87cd8`
- [x] `git diff --check` and tracked secret scan

## Handoff note

- From: `Codex`
- To: `user/team`
- Snapshot: merge commit `6d87cd8` + AR-016 feature commit
- Scope: 领域理解服务、4 个 V2 端点、4 个离线单测、API/FUNCTION_MATRIX/PROJECT_FEATURES 文档与证据
