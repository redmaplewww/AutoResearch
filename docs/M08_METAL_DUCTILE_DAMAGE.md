# M08 金属韧性损伤执行纵切

本纵切把 `WorkPackage -> RunManifest -> deterministic executor -> artifact -> EvidenceItem -> manuscript/reviewer Gate` 落到可运行代码，领域选题为“分子动力学中的金属韧性损伤机理分析”。

## 能力边界

- 执行 Profile 固定为 `metal_ductile_damage_v1`，只接收结构化应变、应力、位错密度、空洞体积分数和 centrosymmetry 序列。
- 不接受任意 shell、LAMMPS 命令或自动优化循环。
- `synthetic_fixture` 用于软件测试，执行证据为 E1，永远不能关闭论文 Results Gate。
- `md_trajectory_summary` 必须提供来源 URI，并使 `source_checksum` 等于规范化观测序列的 SHA-256；执行证据为 E2，仍需论文、环境和独立复验证据共同通过 L3。
- 输出的机制指标只表示提交序列中的时序相关，不自动构成因果机理证明。

## 数据合同

`RunManifest` 记录：项目/研究 run/工作包、Profile、数据分类、输入 checksum、来源、参数、seed、Python/执行器版本、状态、execution ID、输出 artifact、验证项和时间。

后处理器验证应变严格递增、数值有限、应变跨度充分且至少存在一种缺陷观测，并计算：

- 初始应力-应变斜率；
- 峰值应力和峰值应变；
- 峰后 5% 应力下降起始应变；
- 半峰值承载应变；
- 位错、空洞和晶格无序的变化指标。

同一项目内相同 idempotency key 和相同输入只返回原 manifest/执行记录；同 key 改变输入会被拒绝。失败执行保存 `failed` 记录，但不创建结果证据。

## API

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | `/execution/manifests` | 注册有界执行与输入 lineage |
| GET | `/projects/{project_id}/execution/manifests` | 列出 manifest |
| POST | `/execution/manifests/{manifest_id}/execute` | 运行注册的确定性 Profile |
| GET | `/execution/runs/{execution_id}` | 读取执行状态、指标和 artifact |
| GET | `/manuscripts/{manuscript_id}` | 检查稿件 evidence/gap/release 状态 |

主 `/runs` 请求可选提供 `execution_input` 和 `execution_idempotency_key`。应用会在进入 LangGraph 前把大输入写入受控 execution store，Graph state 只携带 manifest ID；到 M08 服务节点执行并用 artifact/evidence enrich Writer handoff。

## CLI

    autoresearch register-execution <project-id> --input-file INPUT.json --idempotency-key KEY
    autoresearch execute-manifest <manifest-id>
    autoresearch execution-status <execution-id>
    autoresearch run <project-id> --idea "..." --execution-file INPUT.json --execution-idempotency-key KEY

真实样例项目位于 `paper-projects/md-metal-ductile-damage-pilot/`。其中 fixture、run artifact 和缺口稿件均保留 synthetic 标签，不代表真实 MD 结果。
