# AR-005 M08 金属韧性损伤软件纵切证据

检查日期：2026-08-22（Asia/Shanghai）
分支：`codex/ar-005-md-ductile-damage-pilot`
目标：验证领域 Profile、RunManifest、确定性后处理、artifact lineage、受管 LLM、真实 HTTP 边界和 synthetic fail-closed；不声明真实 MD 科研结果或生产就绪。

## 实现证据

- 业务 Agent registry 仍恰好五个；M08 是 `execution_service` 确定性节点。
- `metal_ductile_damage_v1` 只处理结构化观测，不接受 shell 命令。
- `RunManifest` 保存数据分类、输入/来源 checksum、参数、seed、Python/执行器版本、状态、execution ID、输出 artifact 和验证项。
- 同项目相同 idempotency key/输入返回原 manifest；同 key 改输入被拒绝；失败执行不创建结果证据。
- synthetic 结果登记为 E1；匹配来源 checksum 的 `md_trajectory_summary` 登记为 E2。
- 主 Graph state 只携带 manifest/execution ID，大输入保存在 execution store；Writer handoff 只增加引用型 artifact/evidence。

## 自动化验证

| 检查 | 结果 |
|---|---|
| `python -m ruff check src tests` | PASS |
| `python -m pytest -W error --cov=autoresearch --cov-report=term-missing -q` | PASS，25 tests，84% statements |
| `autoresearch doctor` | PASS，0.2.0.dev0，agent_count=5，DeepSeek 配置存在，network=false |
| CLI register/execute/status | PASS，manifest `manifest_16b49559507942be`，execution `execution_b10aefcbfc3a4876`，completed，1 evidence，1 artifact |
| 根 Project-to-Act validate | PASS，0 issues |
| Pilot Project-to-Act validate | PASS，0 issues |
| YAML 与 `git diff --check` | PASS；仅工作区换行提示 |

自动化覆盖领域 Profile、manifest 幂等、同 key 改输入、source checksum、非法应变序列、失败不产出证据、真实文件 hash、E1/E2 分类、主 workflow synthetic 阻断、checksum-bound MD summary 消费和 HTTP 合同。

## 真实 LLM 证据

- 受管 GLM `glm-5.2`：真实调用在 60 秒内发生 `ReadTimeout`；run `run_30b03b3cff5049a8` 使用确定性 fallback，并因无论文 blocked。该调用不记为成功。
- 受管 DeepSeek `deepseek-v4-flash`：真实调用成功；run `run_c3357978832d4b77` 保存 `Managed LLM refined the structured research scope.`，生成 5 个检索式，业务仍因无论文在 `waiting_evidence` 阻断。
- AAWO 直接 POST LLM 旅程受固定 15 秒 adapter timeout 限制，报告为 `inconclusive`；随后对已完成的真实 DeepSeek run 做 GET 复核，报告为 `pass`。这只证明当时的连接与结构化范围路径，不证明科研质量或持续可用性。

## 真实 HTTP 客户旅程

目标 listener：`http://127.0.0.1:8137`，loopback，本项目进程。最终 ledger 共 36 条 append-only records。

| 场景 | 结果 | 业务解释 |
|---|---|---|
| health/five-agent/model | pass | 正确 listener，五 Agent，受管模型已配置 |
| LLM direct POST | inconclusive | AAWO adapter 15 秒超时，不放行 |
| observed DeepSeek run | pass | 真实模型 scope 已完成；无论文 blocked |
| synthetic manifest register | pass | planned、分类与输入 hash 存在 |
| deterministic execution | pass | actual_execution=true、artifact/evidence 存在 |
| full workflow synthetic result | pass | 2 条真实 OpenAlex 题录/摘要、执行 completed、稿件 waiting_evidence |
| manuscript synthetic gap | pass | `release_ready=false` 且 unresolved gap 显式包含 `synthetic_fixture` |

完整 HTTP run `run_b33c1d0b69564e6f` 使用两条真实 OpenAlex 题录/摘要与 synthetic fixture：2 篇论文、2 张阅读卡、1 个 manifest、1 个 execution 和 1 个缺口稿件；Reviewer 因 evidence score 65<75 且结果闭环不足阻断。题录/摘要不冒充授权全文。

## 报告与 hash

| 文件 | 状态 | SHA-256 |
|---|---|---|
| `journeys/ar005-health-report.json` | pass | `5aceb14ad4b07f9a4055461217777460f29fe61f13b96f60cf5fcced6fe424ec` |
| `journeys/ar005-llm-scope-report.json` | inconclusive | `649fa933b35d509d7e653fdf511d66c4fb65efd052ddb35c55c3fc4af10fe468` |
| `journeys/ar005-llm-scope-observed-report.json` | pass | `341a9d8514d2da9d61f6faa757abea0d1233fba5950f51b088f7bc9b7bc8bfba` |
| `journeys/ar005-manifest-create-report.json` | pass | `c79dacd3c7aa0b78e4c7549a84ddefe171188e169e094726db8fe202b0e3a930` |
| `journeys/ar005-execution-report.json` | pass | `d331c0db31b6d6fde581b029be32a4fe8b46561be3321880797fb8a444aaa525` |
| `journeys/ar005-workflow-block-report.json` | pass | `17e491e94fdaf49c3236c0d62cadd9e425a024fec808ccad2047912413c5699c` |
| `journeys/ar005-manuscript-gap-report.json` | pass | `cd7176e955bdde515f0ef9a1840ae01058d5221d1b72a2cc40db830e8ca85501` |
| `journeys/ar005-m08-ledger.sqlite3` | append-only ledger | `2e5062930eac973cbb2c0dbe0eb39649a8f5bb0481e0a51fe1157a11f84cbbce` |

## 未完成边界

- 没有许可全文人工盲审、真实 LAMMPS 输入/轨迹、独立 seed/环境复验或真实因果机理结论。
- 没有生产数据库、队列、容器/远程 executor、Web UI、多租户、灾备或外部投稿。
- synthetic fixture 的数值只用于验证软件计算与 Gate，不应在科研引用或对外材料中使用。
