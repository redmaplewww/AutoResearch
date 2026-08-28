# 项目验收

> 执行测试、交付或声明完成前必须读取本文件。没有新鲜证据时不得写成通过。
> 不粘贴密钥、完整个人信息、原始顾客对话或未脱敏工具输出。

## 当前验收结论

- 结论：0.1.0 Foundation、AR-005 M08、AR-006、AR-007、AR-010、AR-011 与 AR-012 独立综述服务包验收通过；生产级 P1–P6、全文级论文与真实 MD 项目仍未验收
- 验收范围：严格五 Agent 本地架构、M08 RunManifest/lineage、受管写作链、同 corpus 综述比较、Writer/Application/API/CLI 与独立 HTTP review-run 调用、证据门禁和独立论文项目
- 最后检查：2026-08-25（54 根测试、2 包测试；clean wheel install；正式 HTTP → Writer → 独立服务 → 两次新鲜 GLM 调用；双账本检查）
- 遗留问题：授权全文/gold corpus/真实 MD/独立复验、长任务队列/重启续跑、生产数据库、备份恢复、Web/认证和真实投稿均未验收

## 验收标准

### P0 规划交付验收标准

| 标准 ID | 标准 | 状态 | 验证方法 | 证据 ID |
|---|---|---|---|---|
| A-P0-001 | 根 Project-to-Act 唯一事实源配置有效 | 已通过 | 根目录运行 `--validate` | E-PLAN-001 |
| A-P0-002 | 详细计划覆盖用户指定全部环节与严格五 Agent | 已通过 | 标题/关键词/角色/约束结构检查 + 人工复核 | E-PLAN-001 |
| A-P0-003 | 功能表是状态唯一清单，包含优先级、依赖、完成条件 | 已通过 | 解析 `PROJECT_FEATURES.md` 并检查功能 ID 唯一 | E-PLAN-001 |
| A-P0-004 | 论文项目模板包含独立 `.project-to-act` 并验证 | 已通过 | 模板根运行 `--validate` | E-TPL-001 |
| A-P0-005 | 模板覆盖 intake/scope/literature/innovation/execution/writing/review/delivery/evidence/handoff/state | 已通过 | 目录与必需文件 allowlist 检查 | E-TPL-001 |
| A-P0-006 | 现有底座能力与缺口基于当前文件和测试，而非推测 | 已通过 | 运行 28 项相关 unittest；检查模板 Agent 数与 pyproject | E-BASE-001 |
| A-P0-007 | LangGraph 与学术检索选择有当前官方来源 | 已通过 | 核对 LangGraph/OpenAlex/Crossref/Semantic Scholar 官方文档 | E-WEB-001 |
| A-P0-008 | 计划未把文档或候选底座写成产品已完成 | 已通过 | 搜索完成/已实现/验收措辞并人工复核 | E-PLAN-001 |

### 0.1.0 Foundation Preview 验收标准

| 标准 ID | 标准 | 状态 | 验证方法 | 证据 ID |
|---|---|---|---|---|
| A-FND-001 | 业务 Agent registry 与运行时实例恰好五个 | 已通过 | enum/registry 单元测试 + HTTP health | E-RUN-001、E-JOURNEY-001 |
| A-FND-002 | LangGraph 父图调用五 Agent 子图并持久化 checkpoint | 已通过 | graph 集成测试、checkpoint API 读取 | E-RUN-001 |
| A-FND-003 | L4 interrupt 使用同 run/thread 恢复 | 已通过 | release pause/resume 集成测试 | E-RUN-001 |
| A-FND-004 | handoff 拒绝自交接、超长上下文和身份错配设计 | 已通过 | Pydantic 负例和统一 HandoffService 路径 | E-RUN-001 |
| A-FND-005 | 无论文不进入阅读，缺实验不进入 DRAFT_REVIEWED | 已通过 | 单元/集成 + 两个真实 HTTP blocked 旅程 | E-RUN-001、E-JOURNEY-001 |
| A-FND-006 | 失效证据、独立来源重复和明确打回 fail-closed | 已通过 | Gate 负例回归 | E-RUN-001 |
| A-FND-007 | 论文读取、陪读和创新候选保留 locator/证据/UNKNOWN 边界 | 已通过 | seed-paper 工作流和陪读测试 | E-RUN-001 |
| A-FND-008 | 稿件修改不覆盖原稿、不新增证据并保持不可发布 | 已通过 | revision 回归和项目文件检查 | E-RUN-001 |
| A-FND-009 | Wiki+Graph 分区阻止跨库边并支持两级检索 | 已通过 | 分区正例/负例 | E-RUN-001 |
| A-FND-010 | 工作包无有效证据不能标记完成 | 已通过 | ExecutionService 负例 | E-RUN-001 |
| A-FND-011 | 子项目 manifest/run index/Project-to-Act 反映运行终态 | 已通过 | 模板/运行投影集成测试 | E-PROJECT-001 |
| A-FND-012 | CLI/API 可运行且配置摘要不泄露秘密 | 已通过 | doctor、ASGI、真实 listener、受管 LLM 最小调用 | E-RUN-001、E-JOURNEY-001、E-LIVE-001 |
| A-FND-013 | 自进化没有自动改源码/策略的执行路径 | 已通过 | proposal-only 状态测试与接口审查 | E-RUN-001 |
| A-FND-014 | 文档覆盖架构、功能、接口、运维、安全、开发和测试 | 已通过 | 文件清单与链接检查 | E-RUN-001 |
| A-FND-015 | 金属韧性损伤 Writer 在缺真实结果时仍生成完整论述框架，且不伪造数值 | 已通过 | 领域工作流回归、全稿结构和占位检查 | E-WRITE-001 |
| A-FND-016 | Writer 使用受管 GLM 与固定 Nature skill，完整保留中间工作流且无人工正文模板 | 已通过 | skill hash 负例、30 tests、真实 GLM receipt、Nature preflight | E-GLM-NATURE-001 |
| A-FND-017 | 固定高 Star STORM 可通过受管 GLM-5.2 和受控公开摘要 corpus 生成完整带引综述，且外部工具不进入五 Agent registry | 已通过 | commit/license/Star、真实 receipt、36 tests、引用/主题/秘密 Gate、双账本 | E-STORM-REVIEW-001 |
| A-FND-018 | 内部 Writer 通过项目内 scientific-review skill 独立生成综述，并在生成后与指定基准做可复核盲评 | 已通过 | 真实 GLM、候选/基准哈希、44 tests、六维盲评、引用/数字/主题 Gate | E-AGENT-REVIEW-001 |
| A-FND-019 | scientific-review 通过原后端 Writer/Application/API/CLI 正式调用并保存状态、失败、审计、幂等与受限产物路径 | 已通过 | 50 tests、HTTP POST/GET、2 个全新 GLM 编辑阶段、路径越界与失败负例 | E-REVIEW-BACKEND-001 |
| A-FND-020 | scientific-review 可作为独立 distribution/FastAPI/CLI 安装运行，原 Writer 可选远程调用且五 Agent 身份不变 | 已通过 | 54 根测试、2 包测试、clean venv、wheel/ZIP CRC、无 LangGraph、安装后真实 HTTP+GLM | E-REVIEW-PACKAGE-001 |
| A-FND-021 | 新领域无需安装或切换领域包，同一 API 根据 topic+corpus 建立情境并驱动写作；核心无单领域控制类型 | 已通过 | 52 根测试、2 包测试、双领域真实 GLM HTTP、静态扫描、wheel/ZIP/clean install | E-CONTEXT-MEMORY-001 |

### 产品运行时验收标准

| 标准 ID | 标准 | 状态 | 验证方法 | 证据 ID |
|---|---|---|---|---|
| A-RUN-001 | 业务 Agent 恰好五个且职责/权限隔离 | 待检查 | 配置 schema + 权限/路由测试 | 无 |
| A-RUN-002 | LangGraph checkpoint 可恢复，interrupt 可人工继续 | 待检查 | 崩溃恢复与 resume 集成测试 | 无 |
| A-RUN-003 | 跨 Agent 交接 100% 结构化且无完整上下文堆砌 | 待检查 | schema/负例/大小限制测试 | 无 |
| A-RUN-004 | 证据 H/P/X/R 分级、claim 绑定、失效/替代可追溯 | 待检查 | 数据模型、迁移与查询测试 | 无 |
| A-RUN-005 | L0–L4 门禁 fail-closed，证据不足/未闭环/打回不能前进 | 待检查 | policy table + bypass/adversarial 测试 | 无 |
| A-RUN-006 | L3/L4 危险动作先检索证据并按需 interrupt | 待检查 | 审计 trace 与无证据负例 | 无 |
| A-RUN-007 | 论文搜索多源、去重、版本、撤稿/更正和检索日志完整 | 待检查 | gold queries + 手工标注集 | 无 |
| A-RUN-008 | 论文读取支持全文 locator、总结、陪读、claim map 和创新候选 | 待检查 | 固定论文集人工盲审 | 无 |
| A-RUN-009 | 创新候选完成最近似工作和反向检索，不把 UNKNOWN 写成创新 | 待检查 | 已知重复 idea 和反例回归 | 无 |
| A-RUN-010 | 工作包与 RunManifest 可复核，未执行计划不能变成结果 | 已通过 | fake-run/adversarial + 实际确定性运行测试 | E-M08-001、E-M08-LIVE-001 |
| A-RUN-011 | 写作只消费已放行 claim，关键事实/数字/结果证据绑定 100% | 待检查 | manuscript claim-citation audit | 无 |
| A-RUN-012 | 审核可定向打回并在修订后复验，无自批或改证据放行 | 待检查 | reviewer/gate 权限测试 | 无 |
| A-RUN-013 | paper/experience/knowledge/user/project/evidence 分区与 ACL 生效 | 待检查 | 跨分区污染和权限负例 | 无 |
| A-RUN-014 | Wiki revision、Graph 投影、vector/FTS 检索可重建且一致 | 待检查 | outbox 水位、重建和一致性测试 | 无 |
| A-RUN-015 | 经验 X0–X4 有复现、反例、晋级/降级、灰度和回滚 | 待检查 | evolution proposal 回归 | 无 |
| A-RUN-016 | 用户画像区分 explicit/inferred/confirmed，可查看/修改/删除 | 待检查 | 隐私与生命周期测试 | 无 |
| A-RUN-017 | 外部副作用幂等，checkpoint 恢复不重复投稿/发送/写入 | 待检查 | 故障注入与 outbox 测试 | 无 |
| A-RUN-018 | 真实论文试点从 idea 到本地稿件完成并保留证据链 | 待检查 | 端到端验收 | 无 |
| A-RUN-019 | 外部投稿/发布、删除/覆盖和高成本操作有 H3 人工批准 | 待检查 | E2E 负例 + audit | 无 |
| A-RUN-020 | 备份、恢复、迁移、秘密扫描、许可和操作手册通过 | 待检查 | 发布清单 | 无 |

### AR-008 V2 软件闭环验收

| 标准 ID | 标准 | 状态 | 验证方法 | 证据 ID |
|---|---|---|---|---|
| A-V2-001 | V2 手册覆盖模块、状态对象、API、按钮追踪、质量门与验收矩阵 | 已通过 | 文档结构与人工复核 | E-AR008-SW-001 |
| A-V2-002 | `/api/v1` 项目、Idea、论文、阅读、综合、报告、稿件、审核、文件、知识与 run 合同可运行 | 已通过 | Ruff、32 tests、ASGI 全客户旅程 | E-AR008-SW-001 |
| A-V2-003 | 未配置模型/网络时不生成模板成果，项目/本地输入仍可保存 | 已通过 | 离线 API 负例与真实浏览器 Idea/检索禁用旅程 | E-AR008-SW-001、E-AR008-UI-001 |
| A-V2-004 | 未人工确认报告不能生成论文稿；稿件修改产生新版本 | 已通过 | API Gate 负例、版本父链断言 | E-AR008-SW-001 |
| A-V2-005 | 可见按钮无空操作，项目文件、知识证据和设置入口可运行 | 已通过 | 静态交互合同测试 + 浏览器实际点击 | E-AR008-UI-001 |
| A-V2-006 | 宽屏和移动端无页面级横向溢出 | 已通过 | 1440×900、390×844 computed layout 与真实截图 | E-AR008-UI-001 |
| A-V2-007 | 20 篇授权论文/30 gold 问题质量 Pilot | 待检查 | locator、引用、综合与冲突人工盲审 | 无 |

### AR-015 scientific-review 前端接入验收

| 标准 ID | 标准 | 状态 | 验证方法 | 证据 ID |
|---|---|---|---|---|
| A-AR015-001 | V2 工作台与最新任意主题 scientific-review 后端位于同一完整分支 | 已通过 | Git 文件树、Python/Next 生产构建 | E-AR015-UI-001 |
| A-AR015-002 | 论文写作页无领域选择器，主题/目标/语言/读者/约束/模式调用正式 Writer review-run | 已通过 | ASGI 合同、Vitest、真实浏览器 GLM 旅程 | E-AR015-UI-001 |
| A-AR015-003 | 运行历史、工作记忆、稿件、grounding 和 context 诊断可读取，任意路径不能读取 | 已通过 | API 正例、越界负例、真实产物回读 | E-AR015-UI-001 |
| A-AR015-004 | 模型/代理超时不生成假稿；失败终态与完成终态可经刷新恢复 | 已通过 | 180 秒真实失败、600 秒 checkpoint 重试、刷新恢复 | E-AR015-UI-001 |
| A-AR015-005 | 宽屏与移动端写作台无页面级横向溢出 | 已通过 | 1440×900、390×844 computed layout 与截图 | E-AR015-UI-001 |
| A-AR015-006 | 根/前端/独立包自动化、构建、依赖审计和 clean install 通过 | 已通过 | 60+6+2 tests、Ruff、lint/typecheck/build、npm audit、wheel install | E-AR015-UI-001 |

## 证据索引

| 证据 ID | 时间 | 方法或命令 | 退出状态 | 版本或文件哈希 | 结果摘要 | 证据位置 | 有效期 |
|---|---|---|---|---|---|---|---|
| E-AR015-UI-001 | 2026-08-28 | AR-008 提交级合入；ASGI；真实 Next→FastAPI→Writer→GLM；失败/恢复；1440×900/390×844；60+6+2 tests；build/audit/clean install | 0（首次真实 run 按证据记录为 ReadTimeout，修复配置后复用 context 成功） | wheel `aef3e8a9...aa76f6`；ZIP `9d1fe0a8...d00794`；run `reviewrun_34d56956b84043db` | 3,635 字符、40 引用、8 来源；未知来源/语料外数字/占位/过程泄漏均 0；context coverage 71.43% 仅诊断；宽/移动无溢出 | `evidence/AR015_FRONTEND_INTEGRATION.json`、`tests/test_workbench_v2.py`、`web/components/scientific-review-studio.test.tsx` | Web/API/模型/代理/包变化前 |
| E-AR008-SW-001 | 2026-08-23 | Ruff；32 pytest；前端 lint/typecheck/4 tests/build；ASGI V2 全旅程 | 0 | AR-008 收口提交后固化 | 项目→Idea→题录→阅读→综合→报告确认→论文版本→审核通过；离线不产假结果 | `tests/test_workbench_v2.py`、`docs/AutoResearch_完整功能设计手册_V2.md` | 代码/合同变化前 |
| E-AR008-UI-001 | 2026-08-23 | 本机 127.0.0.1:3118/8318；真实创建/保存/导入/刷新；1440×900、390×844 | 0 | 截图随分支固化 | 生成与检索准确禁用；Idea/题录持久化；知识证据/文件/诊断可达；无页面级横向溢出 | `evidence/ar008-ui/`、`web/components/interaction-contract.test.ts` | Web/CSS/API 变化前 |
| E-BASE-001 | 2026-08-21 | `python -m unittest tests.test_evidence_and_gates tests.test_knowledge_memory_evolution tests.test_workflow_spec -v`；解析 AutoResearch JSON 与 pyproject | 0 | 嵌套仓库当前工作树 clean；hash 待最终收口 | 28 tests OK；现有模板 14 Agent；LangGraph 为 optional dependency | `DeepReason-Agents-Framework/` 与本轮工具日志 | 30 天或底座变更前 |
| E-WEB-001 | 2026-08-21 | 官方文档核验 | 0 | URL/抓取日期 2026-08-21 | 核验 LangGraph persistence/subgraphs/interrupts 与 OpenAlex/Crossref/S2 API 边界 | `docs/AutoResearch_详细计划书.md` 官方链接 | 90 天；实现启动时刷新 |
| E-PLAN-001 | 2026-08-21 | 根 `--validate`；22 术语/五角色/功能 ID/字段/相对链接/措辞/秘密样式检查 | 0 | 计划 SHA-256 `2b0b0d84...60c1b`；功能表 `6708f591...cb0203` | 计划 529 行；五角色恰好 5；86 个功能 ID 唯一且 7 字段合法；链接通过 | `evidence/P0_PLANNING_EVIDENCE.md` | 文件变化前 |
| E-TPL-001 | 2026-08-21 | 模板 `--validate`；20 个必需路径；外部发布默认关闭；秘密样式检查 | 0 | 模板树 SHA-256 `8e9926a6...3688a2`；21 files | 模板账本有效、结构完整、无密钥样式内容 | `evidence/P0_PLANNING_EVIDENCE.md` | 模板变化前 |
| E-RUN-001 | 2026-08-22 | Python 3.12 clean install；Ruff；pytest warnings-as-errors；coverage；doctor | 0 | 18 tests；84% statements；LangGraph 1.2.11 | 基础合同、Gate、状态、工作流、CLI/API 和秘密边界通过 | `evidence/FOUNDATION_EVIDENCE.md` | 代码或依赖变化前 |
| E-JOURNEY-001 | 2026-08-22 | aawo-agent-tester 对真实本地 HTTP listener 执行 health/create/no-paper/abstract-draft 旅程 | 0 | 四份报告 SHA-256 见证据文件 | 四个旅程 status=pass；业务 blocked 与测试 pass 明确分离 | `evidence/journeys/`、`evidence/FOUNDATION_EVIDENCE.md` | HTTP 合同变化前 |
| E-LIVE-001 | 2026-08-22 | OpenAlex/Crossref/S2 limit=1；受管 DeepSeek JSON connectivity | 部分外部源受限 | OpenAlex/Crossref 成功；S2 HTTPStatusError；LLM call 成功 | 只证明当时边界；不证明检索/生成质量 | `evidence/FOUNDATION_EVIDENCE.md` | 7 天或外部配置变化前 |
| E-PROJECT-001 | 2026-08-22 | 项目实例化/防覆盖/终态投影测试 | 0 | 同 E-RUN-001 | 子项目 manifest、RUN_INDEX、进度 runtime 区块与稿件路径一致 | `evidence/FOUNDATION_EVIDENCE.md` | 模板或投影代码变化前 |
| E-COLLAB-001 | 2026-08-22 | VibeCollab check；根/模板 Project-to-Act validate | 0 | AR-001 9/9；两账本 zero issues | 当前 Git 任务、代码、验收和长期账本一致；private sessions disabled | `.ai-team/TASK.md`、`evidence/FOUNDATION_EVIDENCE.md` | TASK 或账本变化前 |
| E-M08-001 | 2026-08-22 | Ruff；25 tests warnings-as-errors；84% coverage；doctor；CLI register/execute/status；双账本/YAML 校验 | 0 | `0.2.0.dev0`；收口提交后以 Git commit 固化 | 金属韧性损伤 Profile、RunManifest、幂等、hash、失败不产证据、E1/E2 和 workflow Gate 通过 | `evidence/AR005_M08_EVIDENCE.md`、`tests/test_execution_service.py` | 代码/fixture 变化前 |
| E-M08-LIVE-001 | 2026-08-22 | 受管 GLM/DeepSeek；127.0.0.1:8137；AAWO HTTP journeys | GLM/provider timeout 和 AAWO 15s timeout 如实保留；6 pass | run `run_c3357978832d4b77`、`run_b33c1d0b69564e6f`；报告 hash 见证据文件 | DeepSeek scope 成功；synthetic 执行 completed 但稿件 blocked | `evidence/journeys/ar005-*`、`evidence/AR005_M08_EVIDENCE.md` | 7 天或模型/HTTP 合同变化前 |
| E-WRITE-001 | 2026-08-23 | Ruff；26 tests warnings-as-errors；doctor；根/论文 Project-to-Act validate；repo-task-sync；全稿章节/占位/diff 检查 | 0 | implementation commit `4bacb90` | Writer 生成领域化完整框架；手工稿约 9800 字符、35 个标题、0 个待填写/TODO；synthetic 结果仍阻断 | `src/autoresearch/writing_service.py`、`tests/test_execution_service.py`、论文 `05_writing/` | Writer、稿件或研究边界变化前 |
| E-GLM-NATURE-001 | 2026-08-23 | `glm-5.2` 真实五 Agent run、Writer、revision、Figure Legends；Nature preflight；30 tests | 0 | skill commit `878fb404...b7`；digest `5c415ba2...b63` | 2 papers/2 cards/3 innovations；主稿与 4 个中间产物生成；preflight 0 error/0 warning/5 notes | `docs/GLM_NATURE_WRITING.md`、论文 `05_writing/`、`tests/test_writing_skill.py` | 模型、skill、Writer 或稿件变化前 |
| E-STORM-REVIEW-001 | 2026-08-23 | GitHub 实时比较与固定 clone；corpus builder；真实 STORM + `glm-5.2`；Ruff；36 tests；doctor；质量/claim 审计；双账本；repo-task-sync | 0（生成器初次因 `[100]` 晶向误报退出 2，修复负例后复验 0） | STORM `fb951af...5f83`；artifact hash 见脱敏 receipt | 21 条摘要；7,300 中文字符；254 次引用/21 来源；15/15 覆盖；0 未知引用；五 Agent 不变；repo check 9/9 valid | `docs/STORM_GLM_REVIEW.md`、`paper-projects/md-metal-ductile-fracture-review/`、`tests/test_storm_review.py` | 上游、模型、corpus、校验器或稿件变化前 |
| E-AGENT-REVIEW-001 | 2026-08-23 | 内部 Writer + scientific-review skill + 受管 `glm-5.2`；指定绝对路径基准；Ruff；44 tests；doctor；双账本；repo-task-sync | 0（中间 schema/JSON/thinking 与过严数字门禁失败均保留并修复） | candidate `52520d40...a0b6`；baseline `3b959ecc...c6c49`；skill `843f1544...135a9a` | 候选 6,303 中文字符、141 次引用/21 来源、全部门禁 PASS；盲评 candidate 4、baseline 1、tie 1；五 Agent 不变 | `paper-projects/md-metal-ductile-fracture-review/05_writing/MANUSCRIPT_REVIEW_AGENT.md`、`06_review/REVIEW_COMPARISON.*`、`tests/test_agent_review.py` | 模型、skill、corpus、比较器、候选或基准变化前 |
| E-REVIEW-BACKEND-001 | 2026-08-24 | Ruff；50 tests；正式 ASGI HTTP `POST/GET /review-runs`；Writer 委派；受管 `glm-5.2` compare-only 两阶段 | 0 | AR-011 分支提交固化；运行 `reviewrun_587f5b7612a54218` | HTTP 201；持久化 GET 一致；5 Agent/Writer 入口；2 个新鲜编辑阶段；失败/幂等/越界负例通过 | `evidence/AR011_REVIEW_BACKEND_LIVE.json`、`tests/test_review_workflow_service.py` | API、服务、Writer、模型配置或比较器变化前 |
| E-REVIEW-PACKAGE-001 | 2026-08-25 | Ruff；54 根测试；2 包测试；wheel/ZIP 构建与 CRC；clean Python 3.12 安装；安装后 FastAPI 经原 Writer 调用受管 `glm-5.2` | 0 | wheel `3478d459...42cf6`；ZIP `88457cac...15eae`；运行 `reviewrun_618b7f6a651a4611` | HTTP 201、持久化一致、5 Agent/Writer、remote_http、2 个新鲜编辑阶段、provider healthy；clean venv 无 LangGraph | `evidence/AR012_STANDALONE_REVIEW_LIVE.json`、`packages/scientific-review-service/`、`tests/test_review_client.py` | package/core/API/模型配置或部署合同变化前 |
| E-CONTEXT-MEMORY-001 | 2026-08-27 | Ruff；52 根测试；2 包测试；真实 GLM 原主题 generate-only + 软件供应链 context-only HTTP；wheel/ZIP CRC；clean install；领域词/秘密扫描 | 0 | manuscript `91202c64...137d5`；context `64a4918d...369`；cross-domain context `56d2b85b...dd92`；wheel/ZIP 见 SHA256SUMS | 原主题 7,389 字符、137 引用、21 来源、coverage 87.5%；新情境 10 concepts/6 axes/12 sections；同一 API 无领域切换；synthetic fixture 边界显式 | `evidence/AR013_MD_CONTEXTUAL_REVIEW_LIVE.json`、`evidence/AR013_CROSS_DOMAIN_CONTEXT_LIVE.json`、`packages/scientific-review-service/dist/` | request/core/skill/corpus/model/package 变化前 |
| E-THREE-DOMAIN-001 | 2026-08-27 | 同一 `ReviewRunRequest generate_only`；受管 `glm-5.2`；材料/软件/生物医学公开摘要 corpus；grounding/长度/context 诊断 | 0 | manuscript SHA `e99abc7d...33a0`、`bb0fb599...fd1`、`fdc6bf0f...e918` | 三篇 3,366/3,809/4,250 字符；每篇 8 来源；48/35/42 引用；未知来源/语料外数字/占位/过程泄漏均 0；无领域 selector | `evidence/AR014_THREE_DOMAIN_REVIEWS/SUMMARY.json`、`REPORT.md`、三个项目目录 | core/contract/corpus/model/checkpoint/数字门禁变化前 |

## Gate 记录

| Gate ID | 日期 | Gate | 对象 | 结果 | 证据 ID | 豁免与确认人 |
|---|---|---|---|---|---|---|
| G-P0-001 | 2026-08-21 | P0 规划交付 | 计划书、功能表、根账本、论文项目模板 | PASS | E-PLAN-001、E-TPL-001 | 无豁免 |
| G-FND-001 | 2026-08-22 | Foundation Preview 本地交付 | 源码、文档、测试、CLI/API、本地客户旅程 | PASS | E-RUN-001、E-JOURNEY-001、E-LIVE-001、E-PROJECT-001 | 无豁免；真实论文与生产 Gate 保持未通过 |
| G-M08-SW-001 | 2026-08-22 | M08 软件纵切 | 领域 Profile、RunManifest、deterministic execution、artifact lineage、synthetic Gate | PASS | E-M08-001、E-M08-LIVE-001 | 无豁免；真实 MD/论文/生产 Gate 保持未通过 |
| G-AR006-WRITE-001 | 2026-08-23 | GLM/Nature 写作链 | 受管模型、固定 skill、workflow artifacts、clean manuscript、receipt、preflight | PASS | E-GLM-NATURE-001 | 无豁免；真实 Results 与外部发布仍阻断 |
| G-AR007-REVIEW-001 | 2026-08-23 | STORM 摘要级综述链 | 固定上游、受管模型、公开摘要 corpus、中文稿、引用/主题/claim 审计 | PASS（摘要级） | E-STORM-REVIEW-001 | 无豁免；全文 G8 与外部 G9 仍阻断 |
| G-AR010-AGENT-REVIEW-001 | 2026-08-23 | 内部 Writer 综述与指定基准比较 | 受管模型、项目 skill、独立候选、确定性门禁、盲化六维评估 | PASS（摘要级） | E-AGENT-REVIEW-001 | 无豁免；模型评估不替代专家审核，G8/G9 仍阻断 |
| G-AR011-REVIEW-BACKEND-001 | 2026-08-24 | scientific-review 原后端接入 | Writer/Application/API/CLI、持久化状态、幂等、项目路径与真实 GLM HTTP 调用 | PASS（本地同步服务） | E-REVIEW-BACKEND-001 | 无豁免；未宣称队列、重启续跑、全文或专家审核 |
| G-AR012-REVIEW-PACKAGE-001 | 2026-08-25 | scientific-review 独立服务包 | wheel/ZIP、FastAPI/CLI、原 Writer 远程调用、clean install 与真实 GLM HTTP | PASS（独立本地服务） | E-REVIEW-PACKAGE-001 | 无豁免；要求专用虚拟环境，未宣称认证、队列、重启续跑或专家审核 |
| G-AR013-CONTEXT-001 | 2026-08-27 | 跨领域情境与写作核心 | 严格请求、动态情境、通用执行、双领域 HTTP、独立包 | PASS（软件能力） | E-CONTEXT-MEMORY-001 | 第二领域使用 synthetic source fixture；未宣称真实综述、专家审核或生产队列 |
| G-AR014-THREE-DOMAIN-001 | 2026-08-27 | 三领域短综述 | 同一 API/Writer/GLM、三组真实公开摘要、三篇短综述、通用门禁 | PASS（公开摘要级） | E-THREE-DOMAIN-001 | 情境精确术语覆盖仅诊断；未宣称全文系统综述、专家审核、临床建议或出版就绪 |
| G-AR015-FRONTEND-001 | 2026-08-28 | scientific-review 前端正式接入 | V2 Web、版本化 API、Writer/GLM、运行恢复、宽屏/移动与独立包 | PASS（本机同步工作台） | E-AR015-UI-001 | 无 durable worker/认证/全文专家审核声明；公开摘要边界不变 |

## 验收记录

按时间倒序追加：日期、检查范围、证据 ID、结果、遗留问题和结论。失败、跳过与过期证据也必须如实记录。

- 2026-08-28｜AR-015 将 AR-008 V2 工作台与最新 scientific-review 合并：论文写作页无领域选择器，真实 GLM 首次 180 秒超时保存失败终态；超时对齐后复用 context 完成 3,635 字符、40 引用、8 来源稿，刷新恢复正文/情境/质检；宽屏和移动无溢出；60+6+2 tests、build/audit/clean install 通过｜E-AR015-UI-001｜G-AR015-FRONTEND-001 PASS（本机同步工作台）｜遗留：无 durable worker、流式进度、认证或全文专家审核。

- 2026-08-27｜AR-014 三领域短综述：同一 API/Writer/受管 GLM 对材料科学、软件工程和生物医学分别完成 3,366/3,809/4,250 字符正文；每篇 8 个真实公开摘要来源，全部来源/数字/占位/过程泄漏门禁通过；修复通用格式与 checkpoint 身份问题，context 精确术语覆盖保留为诊断｜E-THREE-DOMAIN-001｜G-AR014-THREE-DOMAIN-001 PASS（公开摘要级）｜遗留：无全文系统性召回、专家审核或出版级质量声明。

- 2026-08-27｜AR-013 移除领域控制包并改为项目情境记忆；真实 GLM 原主题完整候选通过来源/数字/coverage 门禁，软件供应链 synthetic fixture 经同一 HTTP context-only 直接启动；独立 0.2.0 wheel/ZIP 与 clean venv 通过｜E-CONTEXT-MEMORY-001｜G-AR013-CONTEXT-001 PASS（软件能力）｜遗留：第二领域不是公开文献综述；盲评 provider 的格式稳定性仍由两组三维输出约束；生产 worker/认证和 G8/G9 不变。

- 2026-08-25｜AR-012 把 scientific-review 打成独立 wheel/ZIP/FastAPI/CLI；54 根测试、2 包测试、CRC、干净安装、无 LangGraph 和最终制品真实 HTTP+`glm-5.2` 通过；原后端仍为五 Agent且 Writer 是入口｜E-REVIEW-PACKAGE-001｜G-AR012-REVIEW-PACKAGE-001 PASS（独立本地服务）｜遗留：专用虚拟环境、无认证/TLS/durable queue/重启续跑；全文与生产 Gate 不变。
- 2026-08-24｜AR-011 把 scientific-review 纳入原后端：Writer/Application/FastAPI/CLI 共用 Review Workflow Service，旧脚本不再旁路；50 tests 通过；正式 HTTP compare-only 触发两个全新 `glm-5.2` 阶段并持久化一致｜E-REVIEW-BACKEND-001｜G-AR011-REVIEW-BACKEND-001 PASS（本地同步服务）｜遗留：本次 live 未重写正文；无 durable queue/流式进度/进程重启续跑｜结论：A-FND-019 通过；生产级长任务能力仍未通过。
- 2026-08-23｜AR-010 内部 Writer：同一 21 条摘要上独立规划、长文、全稿修订与最小主题修复；候选 6,303 中文字符、141 次引用、21 来源；与用户指定基准精确比较为 4 胜/1 负/1 平；44 tests、Ruff、doctor、双账本与协作校验通过｜E-AGENT-REVIEW-001｜G-AR010-AGENT-REVIEW-001 PASS（摘要级）｜遗留：局限/研究空白覆盖广度、全文 locator、专家审核｜结论：A-FND-018 通过；A-RUN-018 投稿级试点仍未通过。
- 2026-08-23｜AR-007 STORM 摘要级综述：固定 commit/license、21 条公开摘要、真实 GLM-5.2、7,300 中文字符、254 次引用、21 来源、15/15 覆盖、36 tests、Ruff、doctor 与双账本通过；初次 `[100]` 晶向误报及修复过程保留｜E-STORM-REVIEW-001｜G-AR007-REVIEW-001 PASS（摘要级）｜遗留：全文 locator、系统性召回、专家审核、venue/图表｜结论：A-FND-017 通过；A-RUN-018 全文/原创研究试点仍未通过。
- 2026-08-23｜AR-005 稿件框架：Writer 领域化框架回归、26 tests、Ruff、doctor、双账本和协作校验通过；完整论述稿无待填写/TODO，synthetic 未写成材料结果｜E-WRITE-001｜论文框架 PASS｜遗留：无许可全文/真实 MD/独立复验/图表｜结论：A-FND-015 通过；A-RUN-018 真实论文试点仍未通过。
- 2026-08-22｜AR-005 M08 软件纵切：25 tests、84% coverage、doctor、CLI、双账本、真实 DeepSeek scope、AAWO 6 pass/1 timeout inconclusive、真实 OpenAlex 题录+synthetic 完整 run 和稿件缺口｜E-M08-001、E-M08-LIVE-001｜G-M08-SW-001 PASS｜遗留：无许可全文/真实 MD/独立复验/生产 executor｜结论：A-RUN-010 软件合同通过；A-RUN-018 真实论文试点仍未通过。

- 2026-08-22｜0.1.0 foundation 收口：18 tests、84% coverage、warnings-as-errors、doctor、四个真实 HTTP 客户旅程、OpenAlex/Crossref 最小 live、S2 受限诊断、受管 LLM 最小 connectivity、子项目运行投影与完整文档｜E-RUN-001、E-JOURNEY-001、E-LIVE-001、E-PROJECT-001｜G-FND-001 PASS｜遗留：严格产品 A-RUN-002–020 多数仍需生产级/真实论文证据｜结论：基础架构和功能纵向切片可运行，不可声明真实论文或生产交付完成。
- 2026-08-21｜P0 收口：计划书、86 项功能表、根/模板 Project-to-Act、模板结构、相对链接、字段、密钥样式和现有底座核验｜E-BASE-001、E-WEB-001、E-PLAN-001、E-TPL-001｜P0 PASS｜遗留：产品运行时全部阶段尚未实现；真实论文试点未开始｜结论：规划交付完成，项目产品不可声明完成。
- 2026-08-23｜AR-006 GLM/Nature：真实 `glm-5.2` 完成 idea/创新/写作/修订/图注；skill hash、内容校验与 30 tests 通过；Nature preflight 0 error/0 warning｜E-GLM-NATURE-001｜软件写作链 PASS｜遗留：许可全文、真实 MD、作者/基金/竞争利益与最终引用样式｜结论：A-FND-016 通过；A-RUN-018 真实结果论文仍未通过。
