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
| P2 论文搜索与读取纵向切片 | 进行中 | Codex | 三连接器、题录、阅读卡、locator、陪读已落地；gold corpus 和人工质量验收待补 | E-RUN-001、E-LIVE-001 | 2026-08-22 |
| P3 创新挖掘与工作执行 | 进行中 | Codex | AR-005 已补 RunManifest、确定性金属损伤后处理、artifact lineage、幂等和 synthetic 结果门禁；真实 MD 待补 | E-RUN-001、E-M08-001、E-M08-LIVE-001 | 2026-08-22 |
| P4 写作与审核 | 进行中 | Codex | GLM + 固定 Nature skill 的完整写作工作流、版本化修改、Figure Legends 与 L3 打回已通过；真实 Results 与 claim audit 待补 | E-RUN-001、E-WRITE-001、E-GLM-NATURE-001 | 2026-08-23 |
| P5 Wiki+Graph、画像与自进化 | 进行中 | Codex | 分区 Wiki/一跳图、画像、经验晋级和 proposal-only 已落地；向量/灰度/回滚待补 | E-RUN-001 | 2026-08-22 |
| P6 真实端到端试点与 v1.0 | 已规划 | 待指定 | `PROJECT_ACCEPTANCE.md` 全部运行时标准通过 | 无 | 未开始 |
| AR-008 V2 项目证据工作台 | 软件闭环已完成 | Codex | 设计手册、API/UI、离线降级、版本/Gate、自动化与真实受管 GLM 浏览器旅程通过；20/30 Pilot 独立待验收 | E-AR008-SW-001、E-AR008-UI-001、E-AR008-LIVE-002 | 2026-08-25 |

## 阻塞项

| 阻塞 | 影响 | 解除条件 | 状态 |
|---|---|---|---|
| 首个 idea 已确定但真实 corpus/MD 输出未提供 | 可建立领域 Profile 和软件纵切，但不能完成真实文献盲审或声明真实金属损伤机理结论 | 为该 idea 提供许可全文和带来源校验的 LAMMPS/MD 轨迹衍生数据 | 不阻塞 AR-005 软件实现；阻塞真实 M16 科研结论验收 |
| embedding 配置与检索模型未选定 | 无法进行真实向量召回质量评测 | 在取得真实论文 corpus 后按安全配置流程选择并锁定版本 | 不阻塞 foundation；阻塞向量验收 |
| 目标部署规模未确认 | Neo4j/对象存储/并发容量只能按默认单团队方案规划 | P1 明确本地单机、内网团队或云端部署 | 待决策 |

## 下一步

1. 完成 AR-005 金属韧性损伤领域 Profile、RunManifest、artifact lineage 和确定性后处理纵切。
2. 用受管 LLM 和真实本地 HTTP listener 验证该选题的范围深化、执行阻断与 synthetic 边界。
3. 取得许可全文和真实 MD 输出后建立 gold query、ReadingCard/locator 人工基准与结果复验。
4. 在生产化前引入 PostgreSQL/pgvector 与可重建图投影，不先扩建无证据 UI。

## 进度历史

按时间倒序追加：日期、完成事项、证据 ID、遗留问题、下一步和确认来源。不要覆盖旧记录。

- 2026-08-25｜完成 AR-008 真实受管 GLM 学生旅程回归｜仅通过可见前端将“分子动力学下的金属断裂综述”从既有 Idea 推进至 3 张 ReadingCard、综合、报告确认、稿件 V2 人工修改、确定性审核、确认定稿与重开恢复；修复模型数组标量兼容、长任务代理/客户端超时、报告/稿件结构校验和旧 blocker 误报；32 个后端测试、4 个前端测试、Ruff、doctor、lint/typecheck/build 通过｜证据：E-AR008-LIVE-002｜遗留：无 PDF 全文且仅 3 篇摘要，20 篇授权 corpus/30 gold 人工盲审未完成｜下一步：取得授权全文后执行独立质量 Pilot｜确认来源：用户本轮继续工作指令。

- 2026-08-23｜完成 AR-008 V2 软件闭环｜完整设计手册、版本化 `/api/v1`、项目级 Web 工作区、离线 fail-closed、报告确认→论文版本→审核链落地；32 个后端测试、4 个前端测试、lint/typecheck/build 和宽屏/移动浏览器旅程通过｜证据：E-AR008-SW-001、E-AR008-UI-001｜遗留：20 篇授权 corpus/30 gold 人工盲审、生产迁移/安全仍未完成｜下一步：真实质量 Pilot｜确认来源：用户本轮实施计划。
- 2026-08-23｜补齐 AR-005 论文框架和 Writer 生成能力｜手工论述稿约 9800 字符、35 个标题且无待填写占位；Writer 对金属韧性损伤选题生成领域化完整章节，缺真实结果时保留论述而非空壳，并继续阻断材料结论；26 tests、Ruff、doctor 和双账本校验通过｜证据：E-WRITE-001｜遗留：全文、真实 MD、图表和 claim audit｜下一步：确认模拟协议并接入真实数据｜确认来源：用户本轮指令。
- 2026-08-22｜完成 AR-005 M08 金属韧性损伤软件纵切｜新增领域 Profile、RunManifest、确定性后处理、artifact lineage、执行 API/CLI、25 tests、真实受管 DeepSeek scope、6 条 pass/1 条 timeout inconclusive HTTP 旅程和实例化论文 Project-to-Act｜证据：E-M08-001、E-M08-LIVE-001｜遗留：许可全文、真实 MD 数据、独立复验、生产 executor 未完成｜下一步：真实 `md_trajectory_summary` 与人工科研验收｜确认来源：用户本轮指令。

- 2026-08-22｜启动 AR-005 M08 金属韧性损伤研究纵切｜已创建 `codex/ar-005-md-ductile-damage-pilot` 并完整携带 AR-004 参考架构工作区；确定性执行、受管 LLM 和真实 HTTP 旅程进入实现｜证据：待生成 E-M08-001/E-M08-LIVE-001｜遗留：真实许可 corpus 和真实 MD 输出未提供，synthetic fixture 只能验证软件链路｜下一步：实现 RunManifest、后处理器和 lineage 门禁｜确认来源：用户本轮指令。

- 2026-08-22｜按用户反馈将任务拆解入口收敛到模块级｜模块版覆盖 M00–M17，原 122 子任务版本保留为详细附录｜遗留：模块负责人和实际 evidence 尚未填写｜下一步：先分配模块负责人，再只细化当前瓶颈模块｜确认来源：用户本轮反馈。

- 2026-08-22｜发布 public GitHub 仓库并补充 M00–M17 任务拆解书｜仓库可见性、main 推送和文档结构已核验｜遗留：分支保护/CI、真实论文试点和生产化仍按任务书待分配｜下一步：由团队填写 owner 并启动 M00-05、M01-02、M02-07、M04-04、M16-01｜确认来源：用户本轮发布与任务拆解指令。

- 2026-08-22｜交付 0.1.0 foundation：VibeCollab 管理的严格五 Agent LangGraph、证据/Gate/状态/handoff、三论文连接器、阅读/陪读/创新、工作包、写作/修改/审核、Wiki+Graph、画像、经验、自进化提案、CLI/API 和论文项目运行投影；18 tests、84% coverage、3 个核心 HTTP 旅程与 1 个健康旅程通过｜证据：E-RUN-001、E-JOURNEY-001、E-LIVE-001、E-PROJECT-001｜遗留：真实 idea/gold corpus/实验/生产数据库/灾备未验收｜下一步：真实论文试点｜确认来源：用户本轮构建指令。
- 2026-08-21｜完成 P0：初始化根 Project-to-Act；核验嵌套 DeepReason 候选底座与官方资料；交付详细计划、86 项功能表和论文项目模板；双层账本/结构/链接/字段/秘密扫描通过｜证据：E-BASE-001、E-WEB-001、E-PLAN-001、E-TPL-001｜遗留：产品运行时尚未实现，真实论文 idea 未提供｜下一步：P1 合同与最小父图｜确认来源：用户本轮指令。
- 2026-08-23｜完成 AR-006 GLM/Nature 写作链｜移除 Writer 人工正文模板；真实 `glm-5.2` 完成 idea 拆解、3 个创新候选、Nature bundle、去防御性修订和 Figure Legends；preflight 0 error/0 warning；真实结果 Gate 保持 blocked｜证据：E-GLM-NATURE-001｜遗留：许可全文、真实 MD、人工科研审核｜下一步：锁定协议并导入真实运行谱系｜确认来源：用户本轮指令。
