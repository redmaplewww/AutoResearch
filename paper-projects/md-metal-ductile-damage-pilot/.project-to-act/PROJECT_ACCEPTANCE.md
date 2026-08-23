# 论文项目验收

## 当前验收结论

- 结论：AR-005 软件 Pilot 与 AR-009 写作质量软件链通过；真实金属韧性损伤科研项目未验收
- 验收范围：领域 Profile、受管 LLM、三阶段 Writer、项目 prose skill、真实 HTTP 边界、RunManifest、deterministic 后处理、artifact lineage、synthetic Gate
- 最后检查：2026-08-23
- 遗留问题：许可全文、真实 MD 数据、独立复验、人工 ReadingCard、真实结果稿和本地复现包

## 验收标准

| 标准 ID | 标准 | 状态 | 验证方法 | 证据 ID |
|---|---|---|---|---|
| PA-001 | project_id、idea、负责人、范围和软件验收已确认 | 已通过 | manifest/overview/intake + validate | PE-M08-001 |
| PA-002 | 领域 Profile 含变量、边界和否证条件 | 已通过 | 合同/领域测试 + charter | PE-M08-001 |
| PA-003 | 受管 LLM 真实调用并保留失败/成功边界 | 已通过 | GLM timeout + DeepSeek observed run | PE-LLM-001 |
| PA-004 | RunManifest 记录输入/环境/seed/status/hash/lineage | 已通过 | 单元、集成、HTTP 旅程和 artifact 检查 | PE-M08-001、PE-HTTP-001 |
| PA-005 | 无效序列、重复 key 变更和失败执行不能产生结果证据 | 已通过 | 负例回归 | PE-M08-001 |
| PA-006 | synthetic fixture 不能关闭论文结果 Gate | 已通过 | 完整 HTTP run + manuscript GET | PE-HTTP-001 |
| PA-007 | 检索协议与真实论文质量人工验收 | 已阻塞 | gold query、许可全文、人工样本 | 无 |
| PA-008 | 真实 MD 工作包、运行和结果独立复验 | 已阻塞 | LAMMPS/环境/checksum/复验审计 | 无 |
| PA-009 | 稿件 claim、数字、图表和引用全绑定真实证据 | 已阻塞 | manuscript claim audit | 无 |
| PA-010 | 本地交付与复现包完整 | 已阻塞 | delivery checklist | 无 |
| PA-011 | 外部投稿有 H3 人工批准 | 未检查 | G9 与外部结果审计 | 无 |
| PA-012 | 论文框架与非结果正文完整，且 synthetic 未被写成材料结论 | 已通过 | 章节、占位符、结果边界与 Git diff 检查 | PE-WRITE-001 |
| PA-013 | GLM 应用固定 Nature skill 生成并保留完整写作流程，clean manuscript 无项目占位/门禁话术 | 已通过 | 真实 receipts、skill hash、Nature preflight、30 tests | PE-GLM-NATURE-001 |
| PA-014 | Nature 规划、正文与全稿语体分离，并以同模型基线/消融/主稿定位写作质量退化 | 已通过 | 项目 skill 校验、完整回归、真实三请求 receipt、描述性诊断报告 | PE-WRITE-QUALITY-001 |

## 证据索引

| 证据 ID | 时间 | 方法或命令 | 退出状态 | 版本或文件哈希 | 结果摘要 | 证据位置 | 有效期 |
|---|---|---|---|---|---|---|---|
| PE-M08-001 | 2026-08-22 | Ruff、25 tests、manifest/idempotency/hash/失败/完整 workflow 回归 | 0 | 收口提交前补 Git commit；artifact 自带 sha256 | M08 软件纵切通过，synthetic E1 | `tests/test_execution_service.py`、`04_execution/runs/` | 代码或 fixture 变化前 |
| PE-LLM-001 | 2026-08-22 | 受管 GLM 调用 + 受管 DeepSeek 真实 run + AAWO 读取复核 | GLM timeout；DeepSeek pass | run `run_c3357978832d4b77` | DeepSeek 完成结构化范围；无论文时 blocked | `evidence/journeys/ar005-llm-scope*.json` | 7 天或模型配置变化前 |
| PE-HTTP-001 | 2026-08-22 | 127.0.0.1:8137 客户旅程，真实题录+synthetic 执行+稿件缺口 | 0 | run `run_b33c1d0b69564e6f` | 执行 completed；稿件 waiting_evidence；6 条 pass、1 条 timeout inconclusive | `evidence/journeys/ar005-*.json`、ledger | HTTP 合同变化前 |
| PE-WRITE-001 | 2026-08-23 | Writer 领域回归、Ruff、26 tests、doctor、双账本/协作校验、全稿章节/正文长度/占位/synthetic 边界检查 | 0 | implementation commit `4bacb90` | 约 9800 字符、35 个标题、0 个待填写/TODO；后续工作流生成完整框架，真实结果仍明确阻断 | `src/autoresearch/writing_service.py`、`tests/test_execution_service.py`、`05_writing/` | Writer、稿件或研究边界变化前 |
| PE-GLM-NATURE-001 | 2026-08-23 | `glm-5.2` 五 Agent run、Writer、revision、Figure Legends；Nature preflight；30 tests | 0 | receipts `1cffc2ec...`、`64bdf124...`；skill digest `5c415ba2...` | 2 papers/2 cards/3 candidates；主稿与 4 个中间产物；preflight 0 error/0 warning | `05_writing/`、`../../../docs/GLM_NATURE_WRITING.md` | 模型、skill 或稿件变化前 |
| PE-WRITE-QUALITY-001 | 2026-08-23 | skill validate；Ruff；pytest warnings-as-errors；doctor；`glm-5.2` 三阶段 Writer；双账本/协作校验 | 0 | run `run_dbfc2156e4fa4193`；manuscript `49715ad5...`；receipt `68b300be...`；73,631 tokens | 基线/消融/主稿与两次真实 timeout 保留；规划污染和 prompt 过载为主要根因；术语后置修正仅离线验证 | `05_writing/WRITING_QUALITY_DIAGNOSIS.md`、`05_writing/WRITING_QUALITY_REPORT.json` | 模型、skill、Writer、术语或稿件变化前 |

## Gate 记录

| Gate ID | 日期 | Gate | 对象 | 结果 | 证据 ID | 豁免与确认人 |
|---|---|---|---|---|---|---|
| PG-SW-001 | 2026-08-22 | 软件 Pilot | 领域 Profile、M08、HTTP/LLM 测试 | PASS | PE-M08-001、PE-LLM-001、PE-HTTP-001 | 无豁免 |
| PG-G6-001 | 2026-08-22 | 真实结果 | synthetic fixture | REVISE/BLOCKED | PE-HTTP-001 | 无豁免；不得升级 |
| PG-WRITE-001 | 2026-08-23 | GLM/Nature 写作 | 工作流、中间产物、主稿、图注与 receipts | PASS | PE-GLM-NATURE-001 | 无豁免；真实结果和发布 Gate 不变 |
| PG-WRITE-QUALITY-001 | 2026-08-23 | 三阶段写作质量 | 项目 prose skill、按需 Nature 规划、独立全稿 pass、真实主稿与诊断 | PASS | PE-WRITE-QUALITY-001 | 无豁免；术语后置修正未冒充重生成，真实 G6–G8 不变 |

## 验收记录

- 2026-08-23｜AR-009 写作质量｜真实 `glm-5.2` 以三请求完成规划、正文和全稿语体；项目 skill、基线/消融/主稿对照及根因报告通过｜结论：PA-014 通过；现有实测稿术语差异保留，真实科研 G6–G8 仍阻塞。
- 2026-08-23｜完整论文论述稿｜非结果章节和结果组织正文已完整展开，事件定义与当前实现一致，未把 synthetic fixture 写成材料结果｜结论：论文框架验收通过；真实科研 G6–G8 仍阻塞。
- 2026-08-22｜AR-005 软件 Pilot｜25 tests、真实 DeepSeek scope、AAWO HTTP 旅程、synthetic manifest/执行/稿件阻断均符合合同｜结论：软件纵切通过；真实科研项目仍阻塞于全文与 MD 数据。
- 2026-08-23｜GLM/Nature 写作链｜真实 `glm-5.2` 完成范围、创新、写作、修订和图注；Nature preflight 0 error/0 warning/5 notes｜结论：PA-013 通过；真实科研 G6–G8 仍阻塞。
