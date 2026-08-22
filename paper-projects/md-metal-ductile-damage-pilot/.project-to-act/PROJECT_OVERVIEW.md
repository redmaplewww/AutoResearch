# 论文项目总览：金属韧性损伤分子动力学机理分析

> 本目录是 AR-005 的真实软件 Pilot；研究结论仍必须由真实文献、MD 数据、复验和人工门禁确认。
> 本目录不得记录密钥、令牌、完整个人信息或未脱敏工具输出。

## 基本信息

- 项目名称：金属韧性损伤分子动力学机理分析
- 项目 ID：md-metal-ductile-damage-pilot
- 项目负责人：Codex（软件纵切）；真实科研结论负责人待指定
- 风险等级：T3 / 中高（外部 LLM 与论文元数据、科研结果误表述风险；外部发布关闭）
- 当前阶段：G0/G1 软件纵切已建立，G3–G8 真实科研验收未完成
- 当前状态：真实受管 LLM 已深化范围；两条 OpenAlex 题录参与 HTTP 纵切；synthetic 后处理已完成并被 Reviewer 正确阻断
- 最后更新：2026-08-22

## 项目目标

- 研究金属在拉伸载荷下位错演化、空洞形核/长大、晶格无序与应力下降的时序关系。
- 明确温度、应变率、晶体取向、尺寸、初始缺陷和势函数对损伤起始与失稳路径的适用边界。
- 先验证 AutoResearch 的证据治理、RunManifest、artifact lineage、结果门禁和稿件缺口机制；取得真实 MD 数据后再进行科研结论验收。

## 范围

### 包含

- 受管 LLM 的研究问题、变量、否证条件和检索计划深化。
- 合规论文元数据、授权全文导入、阅读卡、claim-evidence map 和最近似工作对比。
- 有界的应力-应变、位错密度、空洞体积分数和晶格无序后处理。
- RunManifest、输入/输出 checksum、幂等、失败记录、artifact lineage、稿件与 Reviewer Gate。

### 非目标

- 当前 synthetic fixture 不是 LAMMPS/MD 模拟，不证明任何真实材料机理或数值。
- 不绕过论文访问控制，不把题录/摘要冒充全文，不自主运行高成本模拟。
- 不自动调参、无限搜索、投稿、公开发布或覆盖原始研究资产。

## 技术路线与关键约束

- 业务 Agent 固定为总控、论文搜索、论文读取、写作、审核；执行器为确定性服务节点。
- 领域 Profile 为 `metal_ductile_damage_v1`，输入只接受结构化观测，不开放任意 shell。
- `synthetic_fixture` 结果最高只登记 E1 软件执行证据；带来源和 checksum 的 `md_trajectory_summary` 才能登记 E2。
- 机制指标仅表示提交序列中的时序相关，不自动升级为因果结论。
- 外部发布保持 `external_publication_enabled: false`。

## 数据与安全边界

- 当前数据：公开 OpenAlex 题录/摘要、受管 LLM 的结构化范围摘要、明确标注的 synthetic fixture、应用运行与审计记录。
- 待提供数据：许可全文、LAMMPS 输入、势函数版本、轨迹或可信衍生观测、环境与 seed、独立复验结果。
- 密钥只存在本机受管 `.env.local`，已被 Git 忽略；项目文件只记录 provider/model 和成功/失败状态。

## 当前焦点

- 下一里程碑：0.2.0-md-evidence，导入带 checksum 的真实 MD 轨迹衍生观测并完成独立复验。
- 当前工作重点：收口 AR-005 软件纵切、Project-to-Act、HTTP 旅程和证据包。
- 主要阻塞：尚无授权全文、真实 MD 输出、目标材料/晶向/势函数和科研负责人确认，不能通过 G3–G8。

## 按需读取索引

| 当前任务 | 追加读取 |
|---|---|
| 规划、实施、阻塞处理 | `PROJECT_PROGRESS.md` |
| 新增、修改、删除功能 | `PROJECT_FEATURES.md` |
| 版本、兼容性 | `PROJECT_VERSIONS.md` |
| 测试、交付、完成声明 | `PROJECT_ACCEPTANCE.md` |

## 路线变更记录

- 2026-08-22｜将该项目定位为金属韧性损伤 M08 软件 Pilot，而非已完成真实论文试点｜原因：用户指定选题并要求真实 LLM/Agent 测试，但未提供许可全文和真实 MD 数据｜影响：synthetic 结果只验证软件链路，G3–G8 保持阻断｜证据：PE-M08-001、PE-LLM-001｜确认来源：用户本轮指令。
