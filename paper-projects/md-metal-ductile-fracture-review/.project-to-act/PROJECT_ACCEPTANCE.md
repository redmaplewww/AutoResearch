# 论文项目验收

## 当前验收结论

- 结论：STORM 基准 `PG-AR007-G7 PASS`，内部 Writer 候选比较 `PG-AR010-G7 PASS`，原后端接入 `PG-AR011-BACKEND PASS`，独立服务包 `PG-AR012-PACKAGE PASS`；全文/投稿级 `PG-AR007-G8 BLOCKED`
- 验收范围：固定 21 条公开摘要、STORM 基准、Writer scientific-review、受管 GLM-5.2、正式 Application/API/CLI 与独立服务调用、运行持久化、引用映射和盲化比较
- 最后检查：2026-08-25
- 遗留问题：授权全文、逐 claim locator、材料专家审稿、durable queue/重启续跑、目标期刊、图表和外部批准

## 验收标准

| 标准 ID | 标准 | 状态 | 验证方法 | 证据 ID |
|---|---|---|---|---|
| PA-001 | project_id、范围、负责人、证据策略和非目标明确 | 已通过 | manifest/overview/charter 检查 | PR-E01 |
| PA-002 | 高 Star Agent 的选择、commit 与许可可复核 | 已通过 | GitHub 快照、本地 git、LICENSE | PR-E02 |
| PA-003 | 至少 20 条去重、可追溯的真实公开摘要 | 已通过 | corpus builder、DOI/ID 去重、来源数检查 | PR-E01 |
| PA-004 | GLM-5.2 通过受管配置真实运行且无秘密/原始调用落盘 | 已通过 | receipt、配置诊断、类密钥扫描 | PR-E02、PR-E03 |
| PA-005 | 综述覆盖指定机制、变量、多尺度、局限和方向 | 已通过 | 15 项主题 Gate | PR-E03 |
| PA-006 | 引用编号解析、来源映射和参考文献一致 | 已通过 | 254 次引用、21 个唯一来源、0 未知编号 | PR-E03 |
| PA-007 | 中心材料 claim 在摘要范围内完成交叉核对 | 已通过（摘要级） | 21 条摘要与 16 组中心 claim 人工核对 | PR-E04 |
| PA-008 | 全文 locator、方法/数字与统计质量完成核验 | 已阻塞 | 授权全文逐 claim audit | 无 |
| PA-009 | 材料领域专家审核与 G8 通过 | 已阻塞 | 专家签署与复验 | 无 |
| PA-010 | 可选外部投稿具有 H3 批准 | 候选 | G9 与外部结果审计 | 无 |
| PA-011 | 内部 Writer 在生成阶段不读取基准且使用同一 corpus 独立成稿 | 已通过 | 服务接口、checkpoint、receipt 与候选/基准哈希 | PR-E06 |
| PA-012 | 候选与用户指定绝对路径基准完成确定性指标和六维盲评 | 已通过 | 比较 JSON/Markdown、盲评原文和 SHA-256 | PR-E06 |
| PA-013 | scientific-review 由原后端 Writer/Application/API/CLI 正式调用，状态、失败、审计、幂等与路径边界可复核 | 已通过 | 50 tests、HTTP POST/GET、2 个新鲜 GLM 编辑阶段 | PR-E07 |
| PA-014 | scientific-review 可独立安装运行，原 Writer 可选经 HTTP 调用且五 Agent 身份不变 | 已通过 | wheel/ZIP、clean venv、54+2 tests、无 LangGraph、安装后真实 HTTP+GLM | PR-E08 |
| PA-015 | 本项目可由通用情境记忆链直接成稿，不依赖核心 MD 领域包 | 已通过（摘要级） | 真实 GLM、动态 context/plan/draft/revision、来源/数字/coverage 门禁 | PR-E09 |

## 证据索引

| 证据 ID | 时间 | 方法或命令 | 退出状态 | 结果摘要 | 证据位置 | 有效期 |
|---|---|---|---|---|---|---|
| PR-E01 | 2026-08-23 | corpus builder + Crossref/公开摘要抓取 | 0 | 22 候选、21 收录、1 失败；0 重复 DOI | `02_literature/REVIEW_CORPUS.json` | corpus 变化前 |
| PR-E02 | 2026-08-23 | 固定 STORM + 受管 GLM-5.2 真实运行 | 2 后经确定性复验收口 | 560.897 s；9,026 prompt / 26,510 completion tokens；首次质量失败仅为 `[100]` 晶向误判 | `05_writing/STORM_GLM_RECEIPT.json`、`STORM_OUTLINE.md`、`STORM_DRAFT.md` | 模型、上游、语料或稿件变化前 |
| PR-E03 | 2026-08-23 | `pytest tests/test_storm_review.py` + `validate_storm_review.py` | 0 | 6 tests；7,300 中文字符；254 引用；21 来源；15/15 覆盖；0 未知引用 | `06_review/QUALITY_REPORT.*` | 校验代码或稿件变化前 |
| PR-E04 | 2026-08-23 | 21 条摘要逐条查看与中心 claim 抽查 | 人工通过 | 16 组中心 claim 摘要级支持；4 类硬限制显式保留 | `06_review/CLAIM_AUDIT.md` | 全文导入或稿件变化前 |
| PR-E05 | 2026-08-23 | Ruff、36 tests、doctor、秘密样式、git diff、双账本和 repo-task-sync | 0 | 全部通过；repo-task-sync valid、9/9 | 根任务、`.ai-team/TASK.md` | 代码或账本变化前 |
| PR-E06 | 2026-08-23 | 内部 Writer + 项目 scientific-review skill + 受管 `glm-5.2` + 指定原始绝对路径基准；Ruff；44 tests；doctor；双账本；repo-task-sync | 0（中间长文参数、JSON 外壳、组合引用、过严数字门禁与 thinking 空内容均 fail-closed 后修复） | 候选 6,303 中文字符、141 次引用、21/21 来源；全部门禁 PASS；candidate 4、baseline 1、tie 1 | `05_writing/MANUSCRIPT_REVIEW_AGENT.md`、`AGENT_REVIEW_RECEIPT.json`、`06_review/REVIEW_COMPARISON.*` | 模型、skill、corpus、候选、基准或比较器变化前 |
| PR-E07 | 2026-08-24 | Writer/Application/FastAPI/CLI 正式接入；Ruff；50 tests；真实 HTTP compare-only + 受管 `glm-5.2` | 0 | HTTP 201、持久化 GET 一致、5 Agent、Writer 入口、2 个全新编辑阶段；失败/幂等/越界负例通过 | 根 `evidence/AR011_REVIEW_BACKEND_LIVE.json`、`tests/test_review_workflow_service.py` | API、服务、Writer、模型或比较器变化前 |
| PR-E08 | 2026-08-25 | 独立 wheel/ZIP/FastAPI/CLI；Ruff；54 根测试；2 包测试；clean Python 3.12 安装；安装后原 Writer 经 HTTP 调用受管 `glm-5.2` | 0 | wheel/ZIP CRC；无 LangGraph；HTTP 201；持久化一致；5 Agent/Writer；remote_http；2 个新鲜编辑阶段 | 根 `evidence/AR012_STANDALONE_REVIEW_LIVE.json`、`packages/scientific-review-service/` | package/core/API/模型或部署合同变化前 |
| PR-E09 | 2026-08-27 | 通用 context memory Writer + 真实 GLM generate-only + 根双领域/包验收 | 0 | 7,389 内容字符；137 来源标记；21 来源；数字/占位/流程泄漏为 0；概念覆盖 87.5% | `01_scope/RESEARCH_CONTEXT_MEMORY.json`、`05_writing/MANUSCRIPT_REVIEW_AGENT.md`、根 `evidence/AR013_MD_CONTEXTUAL_REVIEW_LIVE.json` | topic/corpus/skill/model/core 变化前 |

## Gate 记录

| Gate ID | 日期 | Gate | 对象 | 结果 | 证据 ID | 豁免与确认人 |
|---|---|---|---|---|---|---|
| PG-AR007-G0 | 2026-08-23 | 项目输入完整性 | idea、范围、证据边界 | PASS | PR-E01 | 无豁免 |
| PG-AR007-G3 | 2026-08-23 | 摘要 corpus | 21 条 DOI/公开摘要 | PASS（摘要范围） | PR-E01 | 无豁免 |
| PG-AR007-G7 | 2026-08-23 | 本地综述稿 | 稿件、引用、结构、receipt | PASS | PR-E02、PR-E03、PR-E04 | 无豁免 |
| PG-AR010-G7 | 2026-08-23 | 内部 Writer 独立综述与指定基准比较 | 候选、引用/数字/主题 Gate、哈希固定、六维盲评 | PASS | PR-E06 | 无豁免；盲评不是人工同行评议 |
| PG-AR011-BACKEND | 2026-08-24 | scientific-review 原后端接入 | Writer/Application/API/CLI、持久化状态/审计/幂等/路径与真实 GLM HTTP 调用 | PASS（本地同步） | PR-E07 | 无豁免；未宣称队列、重启续跑或专家审核 |
| PG-AR012-PACKAGE | 2026-08-25 | scientific-review 独立服务包 | wheel/ZIP、FastAPI/CLI、原 Writer HTTP 适配、clean install 与真实 GLM | PASS（独立本地服务） | PR-E08 | 无豁免；要求专用虚拟环境，未宣称认证、队列、重启续跑或专家审核 |
| PG-AR013-CONTEXT | 2026-08-27 | 通用情境记忆迁移 | 项目 context、动态写作、来源/数字/coverage | PASS（摘要级） | PR-E09 | 不提升全文 G8/G9 |
| PG-AR007-G8 | 2026-08-23 | 全文级本地交付 | 全文 claim/locator 与专家审查 | BLOCKED | 无 | 不允许豁免 |
| PG-AR007-G9 | 2026-08-23 | 外部投稿/发布 | 任意外部动作 | BLOCKED | 无 | 需 H3 |

## 验收记录

- 2026-08-27｜项目已从核心领域 profile 迁移到 topic+corpus 情境记忆；真实 GLM 候选及门禁通过，研究素材保留在项目而非通用底层｜PR-E09｜PG-AR013-CONTEXT 通过；全文/专家/投稿 Gate 不变。

- 2026-08-25｜scientific-review 独立 wheel/ZIP/FastAPI/CLI、原 Writer HTTP 适配和最终制品真实 `glm-5.2` 验收通过；54 根测试、2 包测试、clean venv、无 LangGraph｜PR-E08｜PG-AR012-PACKAGE 通过；同步服务与 G8/G9 边界保持可见。
- 2026-08-24｜scientific-review 已从脚本旁路改为原后端 Writer/Application/API/CLI 正式能力；50 tests 与真实 HTTP compare-only 两次新鲜 GLM 调用通过｜PR-E07｜PG-AR011-BACKEND 通过；同步单进程与 G8/G9 边界保持可见。
- 2026-08-23｜内部 Writer 使用项目 scientific-review skill 与受管 GLM 独立完成候选稿；生成阶段不读取基准，落盘后与用户指定原始绝对路径稿件比较；候选 4 胜/基准 1 胜/1 平，局限与研究空白广度为唯一明确落后维度｜PR-E06｜PG-AR010-G7 通过；G8/G9 保持阻断。
- 2026-08-23｜真实 STORM + GLM-5.2 生成完整中文综述；引用解析器先因 `[100]` 晶向误报而 fail，修复并增加负例后复验 PASS｜PR-E02、PR-E03｜摘要级 G7 通过。
- 2026-08-23｜全部 21 条摘要与 16 组中心 claim 完成人工摘要级核对；未将该结果外推为全文方法审核｜PR-E04｜G8/G9 保持阻断。
