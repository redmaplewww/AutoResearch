# 项目进度

> 记录当前执行状态与有效工作节点；普通查看、搜索和无状态变化的命令不写入。

## 当前任务

| 任务 | 状态 | 负责人 | 完成条件 | 证据 ID | 最后更新 |
|---|---|---|---|---|---|
| P0-01 现有框架与官方资料核验 | 已完成 | Codex | 本地相关测试通过；LangGraph/论文索引官方能力有来源 | E-BASE-001、E-WEB-001 | 2026-08-21 |
| P0-02 详细计划书与五 Agent 架构 | 已完成 | Codex | 计划书覆盖用户全部环节并通过结构检查 | E-PLAN-001 | 2026-08-21 |
| P0-03 功能表与验收基线 | 已完成 | Codex | 功能状态唯一、每项有优先级/依赖/完成条件 | E-PLAN-001 | 2026-08-21 |
| P0-04 论文项目文件夹模板 | 已完成 | Codex | 模板目录完整，子项目 `.project-to-act` 校验通过 | E-TPL-001 | 2026-08-21 |
| P1-01 状态/交接/证据/Gate 合同 | 进行中 | Codex | 基础 schema、单元测试和 fail-closed 已通过；历史迁移待补 | E-RUN-001 | 2026-08-22 |
| P1-02 最小 LangGraph 父图与五子图 | 进行中 | Codex | SQLite checkpoint/interrupt/resume 已通过；进程重启、分布式幂等待补 | E-RUN-001、E-JOURNEY-001 | 2026-08-22 |
| P2 论文搜索与读取纵向切片 | 进行中 | Codex | 三连接器和基础阅读已落地；AR-007 增加 21 条公开摘要 corpus、受控检索和摘要级 claim 审计；全文 locator/gold corpus 待补 | E-RUN-001、E-LIVE-001、E-STORM-REVIEW-001 | 2026-08-23 |
| P3 创新挖掘与工作执行 | 进行中 | Codex | AR-005 已补 RunManifest、确定性金属损伤后处理、artifact lineage、幂等和 synthetic 结果门禁；真实 MD 待补 | E-RUN-001、E-M08-001、E-M08-LIVE-001 | 2026-08-22 |
| P4 写作与审核 | 进行中 | Codex | GLM/Nature、固定 STORM 与内部 Writer scientific-review 链均已真实运行；独立 wheel/ZIP/FastAPI/CLI 已交付；同一 Writer/API 已完成材料、软件、生物医学三领域公开摘要级短综述；全文与原创 Results Gate 待补 | E-RUN-001、E-WRITE-001、E-GLM-NATURE-001、E-STORM-REVIEW-001、E-AGENT-REVIEW-001、E-REVIEW-BACKEND-001、E-REVIEW-PACKAGE-001、E-THREE-DOMAIN-001 | 2026-08-27 |
| P5 Wiki+Graph、画像与自进化 | 进行中 | Codex | 分区 Wiki/一跳图、画像、经验晋级和 proposal-only 已落地；向量/灰度/回滚待补 | E-RUN-001 | 2026-08-22 |
| P6 真实端到端试点与 v1.0 | 已规划 | 待指定 | `PROJECT_ACCEPTANCE.md` 全部运行时标准通过 | 无 | 未开始 |

## 阻塞项

| 阻塞 | 影响 | 解除条件 | 状态 |
|---|---|---|---|
| 已有真实公开摘要 corpus，但缺授权全文与真实 MD 输出 | 可完成摘要级综述和软件纵切，但不能完成全文盲审或声明原创金属损伤结果 | 提供授权全文 locator 和带来源校验的 LAMMPS/MD 轨迹衍生数据 | 不阻塞 AR-007 内部综述；阻塞全文/原创科研验收 |
| embedding 配置与检索模型未选定 | 无法进行真实向量召回质量评测 | 在取得真实论文 corpus 后按安全配置流程选择并锁定版本 | 不阻塞 foundation；阻塞向量验收 |
| 目标部署规模未确认 | Neo4j/对象存储/并发容量只能按默认单团队方案规划 | P1 明确本地单机、内网团队或云端部署 | 待决策 |

## 下一步

1. 由用户质检 AR-007 的综述结构、机制表述和后续用途。
2. 如进入全文级综述，导入 21 篇授权全文并建立 claim/locator 人工基准与冲突分析。
3. 如继续原创研究线，另行锁定材料/势函数/加载协议并接入真实 MD 输出，不把综述当实验结果。
4. 在生产化前引入 PostgreSQL/pgvector 与可重建图投影，不先扩建无证据 UI。

## 进度历史

按时间倒序追加：日期、完成事项、证据 ID、遗留问题、下一步和确认来源。不要覆盖旧记录。

- 2026-08-28｜完成 AR-015 V2 前端正式接入｜将 AR-008 工作台合入 AR-013 完整分支；新增任意主题 review-run 表单、运行历史、受控产物读取、情境记忆/正文/质量视图；真实 GLM 首次 180 秒超时如实显示，600 秒重试复用情境并完成 3,635 字符、40 引用、8 来源稿，grounding 全通过；刷新恢复终态；1440×900/390×844 无横向溢出；60 根测试、6 前端测试、2 包测试与 clean install 通过｜证据：E-AR015-UI-001｜遗留：同步持久化服务，无 durable worker/流式进度/跨进程自动续跑｜下一步：用户在现有前端验收；生产化另建异步 worker 与认证｜确认来源：用户本轮指令。

- 2026-08-27｜完成 AR-014 三领域短综述真实验收｜同一 `ReviewRunRequest generate_only` 和受管 `glm-5.2` 对材料科学、软件工程、生物医学分别生成 3,366/3,809/4,250 字符短综述；每篇 8 个真实公开摘要来源，引用 48/35/42 次，未知来源、语料外数字、占位符和过程泄漏均为 0；修复术语包装、千位数字、来源 ID 数字误报与 corpus-hash checkpoint 身份；情境精确术语覆盖降为诊断项｜证据：E-THREE-DOMAIN-001｜遗留：公开摘要范围，不替代全文系统综述、专家审核或临床判断｜下一步：用户直接质检三篇稿件｜确认来源：用户本轮指令。

- 2026-08-27｜完成 AR-013 情境记忆重构｜删除核心领域 profile/关键词路由与金属专用执行输入；review 请求严格接收 topic/objective/language/audience/constraints，新增 `context_only`；模型形成 `ResearchContextMemory`，代码只编译计划并执行来源/数字/状态门禁；同一 HTTP 入口真实 `glm-5.2` 完成原主题长文和软件供应链新情境；独立包 0.2.0 构建/CRC/clean install 且无 LangGraph/领域控制内容｜证据：E-CONTEXT-MEMORY-001｜遗留：第二领域语料为明确 synthetic acceptance fixture，未生成可发布综述；同步服务仍无 durable worker｜下一步：用户质检新候选，生产化另建 worker｜确认来源：用户本轮指令。

- 2026-08-25｜完成 AR-012 scientific-review 独立打包｜新增独立 distribution、FastAPI/CLI、能力合同、专用存储配置与原后端远程 client；最终 wheel/ZIP CRC 通过，干净 Python 3.12 环境安装且无 LangGraph；54 个根测试与 2 个包测试通过；安装后服务经原 FastAPI→Writer→HTTP 调用受管 `glm-5.2` 两个全新编辑阶段，HTTP 201、持久化一致、5 Agent 身份不变｜证据：E-REVIEW-PACKAGE-001｜遗留：专用虚拟环境部署；无认证/TLS/durable queue/重启续跑｜下一步：部署时在环回或受控内网启动独立服务并配置原后端 URL｜确认来源：用户本轮指令。

- 2026-08-24｜完成 AR-011 scientific-review 正式后端接入｜统一调用链为 FastAPI/CLI → Application → Writer Agent → Review Workflow Service → AgentReviewService；review run 状态、失败、审计、项目内路径与幂等已落地；50 tests 通过；真实 HTTP compare-only 触发 2 个全新 `glm-5.2` 编辑阶段并持久化查询一致｜证据：E-REVIEW-BACKEND-001｜遗留：当前同步单进程，不含队列/流式进度/进程重启续跑；本次 live 未重复生成正文｜下一步：前端可直接调用 `/review-runs`，生产化时再引入 durable worker｜确认来源：用户本轮指令。
- 2026-08-23｜完成 AR-010 内部 Writer scientific-review 与指定基准比较｜候选 6,303 中文字符、141 次引用、21/21 来源、全部门禁通过；以用户指定原始路径基准做哈希固定与盲化六维 GLM 评估，候选 4 胜/基准 1 胜/1 平；44 tests、Ruff、doctor、双账本和 repo-task-sync 通过｜证据：E-AGENT-REVIEW-001｜遗留：候选在局限与研究空白广度上落后，全文/专家审核仍阻塞｜下一步：用户质检或导入授权全文｜确认来源：用户本轮指令。
- 2026-08-23｜完成 AR-007 固定 STORM + 受管 GLM-5.2 摘要级综述｜22 个候选 DOI 收录 21 条公开摘要；真实运行 560.897 s、9,026/26,510 prompt/completion tokens；定稿 7,300 中文字符、254 次引用、21 个唯一来源、15/15 主题覆盖；36 tests、Ruff、doctor 和双账本通过｜证据：E-STORM-REVIEW-001｜遗留：全文 locator、系统性召回证明、专家审核和目标 venue｜下一步：用户内容质检后决定是否升级全文稿｜确认来源：用户本轮指令。
- 2026-08-23｜补齐 AR-005 论文框架和 Writer 生成能力｜手工论述稿约 9800 字符、35 个标题且无待填写占位；Writer 对金属韧性损伤选题生成领域化完整章节，缺真实结果时保留论述而非空壳，并继续阻断材料结论；26 tests、Ruff、doctor 和双账本校验通过｜证据：E-WRITE-001｜遗留：全文、真实 MD、图表和 claim audit｜下一步：确认模拟协议并接入真实数据｜确认来源：用户本轮指令。
- 2026-08-22｜完成 AR-005 M08 金属韧性损伤软件纵切｜新增领域 Profile、RunManifest、确定性后处理、artifact lineage、执行 API/CLI、25 tests、真实受管 DeepSeek scope、6 条 pass/1 条 timeout inconclusive HTTP 旅程和实例化论文 Project-to-Act｜证据：E-M08-001、E-M08-LIVE-001｜遗留：许可全文、真实 MD 数据、独立复验、生产 executor 未完成｜下一步：真实 `md_trajectory_summary` 与人工科研验收｜确认来源：用户本轮指令。

- 2026-08-22｜启动 AR-005 M08 金属韧性损伤研究纵切｜已创建 `codex/ar-005-md-ductile-damage-pilot` 并完整携带 AR-004 参考架构工作区；确定性执行、受管 LLM 和真实 HTTP 旅程进入实现｜证据：待生成 E-M08-001/E-M08-LIVE-001｜遗留：真实许可 corpus 和真实 MD 输出未提供，synthetic fixture 只能验证软件链路｜下一步：实现 RunManifest、后处理器和 lineage 门禁｜确认来源：用户本轮指令。

- 2026-08-22｜按用户反馈将任务拆解入口收敛到模块级｜模块版覆盖 M00–M17，原 122 子任务版本保留为详细附录｜遗留：模块负责人和实际 evidence 尚未填写｜下一步：先分配模块负责人，再只细化当前瓶颈模块｜确认来源：用户本轮反馈。

- 2026-08-22｜发布 public GitHub 仓库并补充 M00–M17 任务拆解书｜仓库可见性、main 推送和文档结构已核验｜遗留：分支保护/CI、真实论文试点和生产化仍按任务书待分配｜下一步：由团队填写 owner 并启动 M00-05、M01-02、M02-07、M04-04、M16-01｜确认来源：用户本轮发布与任务拆解指令。

- 2026-08-22｜交付 0.1.0 foundation：VibeCollab 管理的严格五 Agent LangGraph、证据/Gate/状态/handoff、三论文连接器、阅读/陪读/创新、工作包、写作/修改/审核、Wiki+Graph、画像、经验、自进化提案、CLI/API 和论文项目运行投影；18 tests、84% coverage、3 个核心 HTTP 旅程与 1 个健康旅程通过｜证据：E-RUN-001、E-JOURNEY-001、E-LIVE-001、E-PROJECT-001｜遗留：真实 idea/gold corpus/实验/生产数据库/灾备未验收｜下一步：真实论文试点｜确认来源：用户本轮构建指令。
- 2026-08-21｜完成 P0：初始化根 Project-to-Act；核验嵌套 DeepReason 候选底座与官方资料；交付详细计划、86 项功能表和论文项目模板；双层账本/结构/链接/字段/秘密扫描通过｜证据：E-BASE-001、E-WEB-001、E-PLAN-001、E-TPL-001｜遗留：产品运行时尚未实现，真实论文 idea 未提供｜下一步：P1 合同与最小父图｜确认来源：用户本轮指令。
- 2026-08-23｜完成 AR-006 GLM/Nature 写作链｜移除 Writer 人工正文模板；真实 `glm-5.2` 完成 idea 拆解、3 个创新候选、Nature bundle、去防御性修订和 Figure Legends；preflight 0 error/0 warning；真实结果 Gate 保持 blocked｜证据：E-GLM-NATURE-001｜遗留：许可全文、真实 MD、人工科研审核｜下一步：锁定协议并导入真实运行谱系｜确认来源：用户本轮指令。
