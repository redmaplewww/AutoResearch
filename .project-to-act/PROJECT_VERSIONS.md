# 项目版本

> 只在版本号、发布状态、升级路径或兼容性发生变化时读取和更新。

## 当前版本

- 版本号：`0.2.0.dev0`
- 版本代号：M08 Metal Damage Software Pilot
- 发布状态：本地开发分支包含 M08 金属韧性损伤纵切、GLM/Nature 写作链和 STORM 摘要级综述链；不是正式发布，也未完成全文/原创研究论文验收
- 兼容性说明：已验证 Python 3.12.10、LangGraph 1.2.11、langgraph-checkpoint-sqlite 3.1.1、Pydantic 2.13.4、FastAPI 0.141.1；SQLite profile 仅承诺本地单进程基础验证。
- 最后更新：2026-08-23

## 下一版本计划

- 目标版本：`0.2.0-literature-pilot`
- 计划内容：真实论文 idea/gold corpus、许可明确全文、检索/阅读人工评测、RunManifest 与真实 baseline 试点，并补 checkpoint 重启和幂等回归。
- 发布条件：P1 严格验收补齐；至少一个真实论文项目从检索到本地缺口稿件保留完整 evidence/gate/handoff/run 链；不把试点结果外推为通用质量。

## 版本路线

| 版本 | 目标 | 主要范围 | 发布 Gate |
|---|---|---|---|
| `0.1.0-plan` | 规划基线 | 计划书、功能表、项目模板、验收与差距分析 | 文档和账本验证 |
| `0.1.0` | Foundation Preview | 可运行五 Agent 纵向切片、SQLite checkpoint、CLI/API、基础知识与进化 | foundation 自动化与本地旅程 |
| `0.2.0-literature-pilot` | 文献试点 | 真实 corpus、人工 gold set、RunManifest 与真实本地论文项目 | P1/P2 严格验收 |
| `0.3.0-literature` | 文献闭环 | 多源检索、全文读取、陪读、论文库、claim map | P2 验收 |
| `0.4.0-research` | 研究执行 | 创新反检索、工作包、RunManifest、结果验证 | P3 验收 |
| `0.5.0-writing` | 稿件闭环 | 提纲、写作、修改、润色、引用和审核 | P4 验收 |
| `0.6.0-learning` | 知识与进化 | Wiki+Graph、分级检索、画像、经验晋级/降级 | P5 验收 |
| `1.0.0` | 可交付 | 真实端到端论文项目、备份恢复、手册和安全验收 | P6 全部 Gate |

## 版本历史

按时间倒序追加：版本号、日期、状态、主要变更、原因、兼容性、证据 ID 和 Gate 结果。

- `0.2.0.dev0` / standalone `0.2.0`｜2026-08-28｜AR-015 V2 frontend integration｜V2 项目工作台与任意主题 Writer scientific-review 合并；新增版本化 Web API、受控文本产物预览、运行/情境/正文/质量视图和长调用恢复；standalone 重建｜原因：用户要求正式更新到现有前端｜兼容性：旧 `/review-runs` 与报告→稿件链保留；ReviewRunRecord 新增有默认值的请求摘要字段；模型默认超时由 180 秒增至 600 秒；Web 新增 undici 7.29 代理依赖｜证据：E-AR015-UI-001｜Gate：本机前后端与公开摘要级真实 GLM PASS，异步 worker/认证/全文专家 Gate 仍 BLOCKED。

- `0.2.0.dev0` / standalone `0.2.0`｜2026-08-27｜AR-014 three-domain short-review acceptance｜同一 Writer/API/受管 GLM 完成材料、软件、生物医学三篇真实公开摘要级短综述；长度约束优先、术语/数字格式归一化、corpus-hash checkpoint 与情境覆盖诊断落地｜原因：用户要求用三个领域验证无需领域包即可直接写作｜兼容性：API 字段不变；context 精确术语 coverage 由硬 Gate 改为诊断，来源与数字 grounding 仍 fail-closed；独立包重新构建｜证据：E-THREE-DOMAIN-001｜Gate：三领域公开摘要级 PASS，全文/专家/生产 Gate 仍 BLOCKED。

- `0.2.0.dev0` / standalone `0.2.0`｜2026-08-27｜AR-013 contextual research memory｜取消领域包对写作与执行的控制；新主题直接通过同一 API 建立情境，正文链与独立包保持五 Agent/Writer 入口兼容｜原因：用户禁止把单一科研领域写死为底层 Agent｜兼容性：ReviewRunRequest 新增必填 topic 且 extra=forbid，旧调用必须补 topic；旧金属执行 schema 退出公共合同；0.1.0 独立包由 0.2.0 取代｜证据：E-CONTEXT-MEMORY-001｜Gate：跨领域软件能力 PASS，全文/专家/生产 Gate 仍 BLOCKED。

- `0.2.0.dev0`｜2026-08-25｜AR-012 scientific-review 独立服务包｜独立 wheel/ZIP/FastAPI/CLI、原 Writer HTTP 适配器、专用存储与受管 GLM 验收｜原因：用户要求把写作模块单独打包｜兼容性：原后端默认进程内行为与五 Agent 不变；远程服务必须使用专用虚拟环境｜证据：E-REVIEW-PACKAGE-001｜Gate：独立本地服务 PASS，生产认证/队列与全文 G8/G9 BLOCKED。

- `0.2.0.dev0`｜2026-08-24｜AR-011 scientific-review 正式后端接入｜Writer/Application/FastAPI/CLI 共用持久化 Review Workflow Service，旧脚本改走正式入口；真实 HTTP + managed GLM compare-only 验收｜原因：用户要求与原工作流和 Agent 适配，难耦合部分作为原后端可调用的独立服务｜兼容性：五 Agent 与原 LangGraph 主图不变；新增同步 API，不宣称队列或重启续跑｜证据：E-REVIEW-BACKEND-001｜Gate：软件接入 PASS，全文 G8/外发 G9 BLOCKED。
- `0.2.0.dev0`｜2026-08-23｜AR-010 内部 Writer 综述比较链｜项目内 scientific-review skill、受管 GLM 规划/长文/修订、来源门禁、检查点与指定 STORM 基准盲评｜原因：用户要求让内部 Agent 独立写综述并检查质量差距｜兼容性：仍恰好五个业务 Agent；公开摘要级内部稿，不提升全文/投稿 Gate｜证据：E-AGENT-REVIEW-001｜Gate：摘要级 PASS，G8/G9 BLOCKED。
- `0.2.0.dev0`｜2026-08-23｜AR-007 STORM 摘要级综述链｜固定高 Star STORM、受管 GLM-5.2、21 条公开摘要 corpus、本地双语检索、确定性引用/质量 Gate、完整中文综述和独立 Project-to-Act｜原因：用户要求排除自动优化并实际生成 MD 金属韧性断裂综述｜兼容性：STORM 保持隔离，五 Agent registry/状态机/Gate 不变；外部依赖使用兼容固定版本｜证据：E-STORM-REVIEW-001｜Gate：摘要级本地综述 PASS，全文/投稿 BLOCKED。
- `0.2.0.dev0`｜2026-08-23｜AR-005 稿件框架更新｜金属韧性损伤 Writer 由占位式草稿升级为领域化完整论述框架，同时保留真实 Results Gate｜原因：用户要求正文可审阅且不能只留占位｜兼容性：Manuscript 合同不变；领域稿新增章节键｜证据：E-WRITE-001｜Gate：框架 PASS，真实论文/MD Gate 未通过。
- `0.2.0.dev0`｜2026-08-22｜AR-005 开发分支｜金属韧性损伤领域 Profile、RunManifest、确定性后处理、artifact lineage、execution API/CLI、真实 LLM/HTTP Pilot 和实例化 Project-to-Act｜原因：用户要求参考新架构继续完整功能开发并以该领域真实测试｜兼容性：保留 0.1.0 五 Agent/SQLite 合同；新增可选 execution_input 与执行接口｜证据：E-M08-001、E-M08-LIVE-001｜Gate：软件纵切待最终收口，真实论文/MD/生产 Gate 未通过。

- `0.1.0`｜2026-08-22｜Foundation Preview｜严格五 Agent、LangGraph/SQLite、证据门禁、检索/阅读/创新/工作包/稿件、Wiki+Graph、画像/经验/提案、CLI/API 和项目运行投影｜原因：用户要求架构和基础功能完整落地｜兼容性：仅经验证的 Python 3.12 本地 profile；旧规划文档无运行时兼容承诺｜证据：E-RUN-001、E-JOURNEY-001、E-LIVE-001、E-PROJECT-001｜Gate：G-FND-001 PASS，P1–P6 严格 Gate 未全部通过。
- `0.1.0-plan`｜2026-08-21｜规划交付完成｜建立规划、功能、项目模板与验收基线｜原因：先固化架构和不可变约束｜兼容性：仅文档，不代表运行时实现｜证据：E-PLAN-001、E-TPL-001｜Gate：G-P0-001 PASS。
- `0.2.0.dev0`｜2026-08-23｜AR-006 GLM/Nature 写作链｜受管 `glm-5.2`、固定 Nature skill、完整写作中间产物、脱敏 receipt、一次有界修复和防御性语言验收｜原因：用户要求禁止人工代写并保留 Nature 全流程｜兼容性：五 Agent 与 Gate 不变；Manuscript 增加生成元数据，Nature Article 增加 Figure Legends｜证据：E-GLM-NATURE-001｜Gate：软件写作链 PASS，真实 MD/论文 Gate 未通过。
