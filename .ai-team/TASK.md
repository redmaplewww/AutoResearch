# Current Task

- ID: `AR-005`
- Title: `Implement the M08 metal ductile-damage pilot and complete manuscript framework`
- Status: `handoff`
- Owner: `Codex`
- Next owner: `user/team`

## Goal

在完整保留 AR-004 参考架构文档的基础上，优先补齐 M08 工作执行与结果闭环，并用“分子动力学中的金属韧性损伤机理分析”建立可运行的领域纵向切片。该纵切必须贯通受管 LLM 研究范围深化、论文证据、领域工作包、RunManifest、受控分析执行、artifact lineage、结果门禁、缺口稿件、审核打回和项目文件投影。

## Acceptance scenarios

- [x] 当前分支完整包含 AR-004 的参考架构文档、README 入口和本任务代码/台账更新。
- [x] 业务 Agent registry 仍恰好包含 `orchestrator`、`paper_search`、`paper_reader`、`writer`、`reviewer`；执行器是确定性服务节点，不新增业务 Agent。
- [x] 金属韧性损伤领域 Profile 能生成可证伪问题、变量、停止条件和领域工作包，且未知项不会被写成事实。
- [x] `RunManifest` 记录输入校验、数据分类、分析 Profile、参数、环境、seed、状态、输出 hash 和 lineage；相同幂等键不会重复执行。
- [x] 内置金属损伤后处理器能对受控应力-应变/缺陷序列生成可复核指标和 JSON artifact；无效数据、伪造完成状态和 synthetic fixture 的稿件放行均 fail closed。
- [x] API 与 CLI 使用同一应用服务，可创建/读取 manifest、执行/读取 run，并可从主 workflow 消费合格结果证据。
- [x] 用真实本地 HTTP listener 跑通正常计算、无输入阻断和 synthetic 不可作为论文真实结果的客户旅程，报告进入 append-only evidence ledger。
- [x] 使用 `llm-api-config` 的受管配置实际调用 LLM，对指定选题返回结构化研究范围；失败时明确记录 blocked/inconclusive，不用离线结果冒充外部成功。
- [x] 在不伪造真实 MD 数值、图表或引用的前提下，形成摘要、引言、相关工作、假设、方法、实验设计、结果组织、讨论、局限性、结论和补全清单均有正文的完整论文论述稿。
- [x] Ruff、pytest warnings-as-errors、doctor、Project-to-Act validate、repo-task-sync check 全部通过并记录新鲜证据。

## Invariants

- 保持恰好五个业务 Agent；证据、门禁、执行、状态、知识、画像和项目管理均为确定性服务或节点。
- Gate 决定、状态转换、证据有效性、数据分类和人工批准不能由 LLM 覆盖。
- `synthetic_fixture` 只证明软件链路和计算逻辑，不得写成真实 MD 模拟或真实金属损伤机理结论。
- 只有带输入 checksum、运行状态、输出 checksum 和验证记录的执行结果才能成为实验证据；计划或失败输出永远不是结果。
- 不运行任意用户 shell 命令，不自动修改/合并代码，不启动无限优化循环，不外发或发布稿件。
- 不提交密钥、`.env.local`、原始提示、模型原始响应、完整论文或未经许可数据。

## Decisions

- AR-005 从当前 AR-004 未提交工作区切出，作为包含参考架构、实现、项目账本和测试证据的完整分支。
- 当前实现聚焦 M08 与领域 Pilot 纵切，不把 PostgreSQL/pgvector/Neo4j、多租户 Web UI 或真实 LAMMPS 大规模模拟虚报为本分支完成。
- 领域执行采用固定注册表中的确定性后处理器；输入为轨迹衍生的结构化观测，不开放任意命令执行。
- 真实 LLM 用于研究范围和检索计划深化，科研结果与 Gate 仍由证据和确定性服务控制。
- 用户要求的“正文填充”按完整研究论证稿实现：能够由作者直接审阅和继续补数据，但现有 synthetic 数值不进入材料结果，真实 Results Gate 继续阻断。

## Completed

- 已恢复 0.1.0 Foundation、M00–M17 计划和 Project-to-Act 事实源。
- 已核对 AR-004 参考架构、当前未提交文件和 `origin/main` 一致基线。
- 已创建 `codex/ar-005-md-ductile-damage-pilot`，完整携带当前工作区。
- 已实现 `metal_ductile_damage_v1`、领域工作包、RunManifest、deterministic 后处理、artifact lineage、E1/E2 分类、幂等和失败不产证据。
- 已把 M08 服务节点接入 LangGraph，并把大输入保存在 execution store、state 只携带稳定 ID。
- 已扩展 execution/manuscript API 与 register/execute/status CLI，版本升级为 `0.2.0.dev0`。
- 已实例化 `paper-projects/md-metal-ductile-damage-pilot`，完整维护独立 Project-to-Act、fixture、run artifact、缺口稿件和运行索引。
- 已用受管 GLM/DeepSeek 和真实 loopback listener 测试；GLM/provider timeout 与 AAWO 15 秒 timeout 保留为非通过证据，DeepSeek observed run 与 6 条 HTTP 旅程通过。
- 已完成 25 tests、84% coverage、Ruff、doctor、CLI、YAML、双账本和协作校验。
- 已将原缺口稿扩写为约 9800 字符的中文论文论述稿，并同步完成论文提纲、真实结果落位表、事件定义、对照矩阵、复验方案和证据边界。
- 已修正 WritingService 的金属韧性损伤领域化生成路径并新增回归，后续工作流在无真实结果时仍生成完整论述章节，不再退化为一行占位稿。

## Pending

- AR-005 软件分支无剩余实现项。
- 项目级后续仍需用户/科研负责人确认或提供许可全文、目标材料/晶向/势函数、真实 MD 数据和独立复验；完整正文框架已经形成，但这些外部输入仍不能伪造完成。
- PostgreSQL/队列/容器 executor/Web UI/生产灾备仍按 M17 推进，不属于 AR-005。

## Next step

由用户/团队审阅完整论述稿并确认材料体系与模拟协议；随后导入许可全文和带 checksum 的真实 `md_trajectory_summary`，按稿件中的结果落位表补齐图表与材料结论。

## Verification

- [x] `.venv\Scripts\python.exe -m ruff check src tests`
- [x] `.venv\Scripts\python.exe -m pytest -W error -q`
- [x] `.venv\Scripts\autoresearch.exe doctor`
- [x] Project-to-Act 根与 Pilot `--validate`
- [x] 真实 HTTP 客户旅程报告状态核验与 evidence ledger 检查
- [x] 受管 LLM 真实结构化调用（只记录脱敏元数据、状态和 artifact hash）
- [x] `node .ai-team/check.mjs --base main`

## Handoff note

- From: `Codex`
- To: `user/team`
- Summary: AR-005 完整分支已收口；M08 软件纵切、真实 LLM/HTTP 证据、实例化 Pilot 和正文完整的研究论述稿均在分支内。synthetic fixture 与题录/摘要只验证软件路径，真实论文结果/MD/生产 Gate 仍保持未通过。
