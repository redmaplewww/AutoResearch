# 论文项目进度

## 当前任务

| 任务 | 状态 | 负责人 | 完成条件 | 证据 ID | 最后更新 |
|---|---|---|---|---|---|
| T-000 实例化论文项目 | 已完成 | Codex | manifest、idea、唯一账本和 G0 软件范围有效 | PE-M08-001 | 2026-08-22 |
| T-010 Idea 拆解与深化 | 进行中 | 总控 Agent | 领域 Profile 与真实 LLM 范围已生成；待科研负责人确认 | PE-LLM-001 | 2026-08-22 |
| T-020 文献检索与筛选 | 进行中 | 论文搜索 Agent | HTTP Pilot 使用两条真实 OpenAlex 题录；gold query/许可全文待补 | PE-HTTP-001 | 2026-08-22 |
| T-030 论文读取与创新候选 | 进行中 | 论文读取 Agent | 2 张摘要级阅读卡和 3 个 GLM 假设已形成；许可全文、反检索和人工基准待补 | PE-GLM-NATURE-001 | 2026-08-23 |
| T-040 工作包与研究执行 | 进行中 | Codex/总控 Agent | synthetic 纵切已闭环；真实 MD RunManifest 与复验待补 | PE-M08-001、PE-HTTP-001 | 2026-08-22 |
| T-050 稿件写作与修改 | 进行中 | 写作 Agent | 三阶段 GLM 主稿、四份规划产物、prose skill、图注、issues、receipt 与质量诊断已生成；真实 Results 和 claim audit 待补 | PE-WRITE-001、PE-GLM-NATURE-001、PE-WRITE-QUALITY-001 | 2026-08-23 |
| T-060 审核与本地交付 | 已阻塞 | 审核 Agent | synthetic 缺口已正确打回；真实 G7/G8 未通过 | PE-HTTP-001 | 2026-08-22 |

## 阻塞项

| 阻塞 | 影响 | 解除条件 | 状态 |
|---|---|---|---|
| 无授权全文 | 不能完成定位阅读、方法/限制核验和相关工作覆盖 | 提供开放获取或用户有权使用的全文 | 硬阻塞 G3/G4 |
| 无真实 MD 数据与环境清单 | synthetic 数值不能写入真实 Results | 提供输入/轨迹衍生观测、checksum、势函数、环境和 seed | 硬阻塞 G6–G8 |
| 材料体系与目标 venue 未锁定 | 无法确定对照、指标和稿件格式 | 科研负责人确认材料/晶向/尺寸/势函数与目标 venue | 阻塞真实 Pilot 收口 |

## 下一步

1. 科研负责人确认材料体系、晶向、缺陷、势函数、温度/应变率矩阵和停止条件。
2. 导入许可全文，建立 gold query、人工 ReadingCard 和最近似工作反例。
3. 用带 checksum 的真实 `md_trajectory_summary` 重跑 manifest，并由独立环境复验。
4. 只有 Reviewer 和 deterministic Gate 均通过后，才把真实结果写入交付稿。

## 进度历史

- 2026-08-23｜AR-009 写作质量复测｜新增项目科学正文 skill，固定 Nature skill 改为按需规划，并增加不接触规划字段的独立全稿 pass；最终真实 run `run_dbfc2156e4fa4193` 完成 3 次 `glm-5.2` Writer 请求，生成主稿、receipt 和根因报告｜证据：PE-WRITE-QUALITY-001｜遗留：实测稿“空穴”与项目“空洞”不一致，术语上下文修正仅离线验证；无真实 MD/全文｜下一步：术语确认后受管重生成并接入真实结果。
- 2026-08-23｜完整论文论述稿｜将原占位缺口稿扩写为摘要、引言、相关工作、研究假设、MD 方法、时序定义、实验矩阵、结果组织、讨论、局限性、结论和补全清单均有正文的可审阅草稿；synthetic 数值未写成材料结果｜证据：PE-WRITE-001｜遗留：真实全文、MD 结果和 claim audit｜下一步：科研负责人确认模拟协议并接入真实数据。
- 2026-08-22｜AR-005 软件纵切｜真实 DeepSeek 受管模型完成结构化范围深化；首次 GLM 调用 ReadTimeout 被保留为失败证据；五 Agent HTTP 流程使用两条 OpenAlex 题录和 synthetic fixture，执行完成但稿件被正确阻断｜证据：PE-LLM-001、PE-HTTP-001｜遗留：无许可全文和真实 MD 结果｜下一步：真实数据与人工科研确认。
- 2026-08-22｜项目实例化｜创建独立 Project-to-Act、idea、manifest 和本地项目目录｜证据：PE-M08-001｜下一步：范围与执行纵切。


- 2026-08-23｜GLM/Nature 完整写作链｜`glm-5.2` 从真实题录/阅读卡/创新候选生成 brief、blueprint、figure-claim matrix、paragraph map、主稿和 Figure Legends；去防御性修订通过；preflight 0 error/0 warning｜证据：PE-GLM-NATURE-001｜遗留：全文、真实 MD 与作者声明｜下一步：科研负责人锁定协议并提供真实谱系。

<!-- AUTORESEARCH:RUNTIME:BEGIN -->
## AutoResearch 运行投影

- 当前 run：run_dbfc2156e4fa4193
- 运行状态：blocked
- 生命周期：waiting_evidence
- 论文/阅读卡：2/2
- 稿件：manuscript_49715ad55d314f5d
- 阻塞：required work and result lineage are not closed loop
- 详细索引：state/RUN_INDEX.jsonl
<!-- AUTORESEARCH:RUNTIME:END -->
