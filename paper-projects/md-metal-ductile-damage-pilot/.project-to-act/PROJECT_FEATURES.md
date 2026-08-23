# 论文项目功能

> 本表只记录本论文项目的实际状态；synthetic 软件证据不等于真实科研完成。

## 状态定义

- 已规划：已纳入范围但未开始
- 进行中：已有实现或证据，但完成条件未全部满足
- 已阻塞：等待真实外部输入或人工决定
- 已完成：完成条件满足且有新鲜证据
- 候选：默认关闭或尚未批准

## 功能清单

| 功能 ID | 功能 | 优先级 | 状态 | 依赖 | 完成条件 | 证据 ID |
|---|---|---|---|---|---|---|
| PF-001 | 项目实例化与 G0 软件范围 | P0 | 已完成 | idea/负责人/边界 | manifest、idea、账本有效且外发关闭 | PE-M08-001 |
| PF-002 | Idea 拆解与深化 | P0 | 进行中 | PF-001 | Profile/LLM 输出经科研负责人确认 | PE-LLM-001 |
| PF-003 | 论文检索、去重与筛选 | P0 | 进行中 | PF-002 | gold query、真实题录、排除理由与召回缺口人工验收 | PE-HTTP-001 |
| PF-004 | 全文总结与阅读陪跑 | P0 | 已阻塞 | PF-003/许可全文 | 阅读卡与问答绑定全文 locator | 无 |
| PF-005 | 综合与创新候选 | P0 | 进行中 | PF-004 | GLM 已形成 3 个可证伪候选；最近似工作与反检索审核待补 | PE-GLM-NATURE-001 |
| PF-006 | RunManifest 与确定性执行 | P0 | 进行中 | PF-002 | synthetic 软件纵切已通过；真实 MD 输入和复验未完成 | PE-M08-001、PE-HTTP-001 |
| PF-007 | artifact hash 与 lineage | P0 | 进行中 | PF-006 | 输入/输出/环境/运行/证据/稿件数字可追溯 | PE-M08-001 |
| PF-008 | 稿件生成与缺口保护 | P0 | 进行中 | PF-003,PF-006 | Nature 按需规划、项目 prose skill、独立全稿 pass、clean manuscript、Figure Legends 与 receipts 完成；真实 Results 待补 | PE-WRITE-001、PE-GLM-NATURE-001、PE-WRITE-QUALITY-001 |
| PF-009 | Reviewer 打回与结果 Gate | P0 | 进行中 | PF-008 | synthetic 无法放行已验证；真实复验待补 | PE-HTTP-001 |
| PF-010 | 本地复现交付 | P0 | 已阻塞 | PF-004–PF-009 | 真实数据、许可、复验和交付清单闭环 | 无 |
| PF-011 | 外部投稿/发布 | P2 | 候选 | PF-010 + H3 | 默认关闭；具名人工批准与外部结果审计 | 无 |

## 功能变更历史

- 2026-08-23｜PF-008｜新增项目 prose skill 与三阶段 GLM Writer；保留基线、消融 revision、真实 usage 和质量诊断，确认规划语言污染是可分离因素｜证据：PE-WRITE-QUALITY-001｜确认来源：用户本轮指令。
- 2026-08-23｜PF-008｜论文由占位缺口稿升级为正文完整的研究论述稿和结果落位提纲，仍以显式证据边界阻断 synthetic 材料结论｜证据：PE-WRITE-001｜确认来源：用户本轮指令。
- 2026-08-22｜PF-001–PF-011｜把模板状态替换为 AR-005 实际软件 Pilot 状态；RunManifest/lineage/synthetic Gate 有证据，真实全文/MD/投稿保持未完成｜证据：PE-M08-001、PE-LLM-001、PE-HTTP-001｜确认来源：用户本轮指令。
- 2026-08-23｜PF-002/005/008｜接入受管 GLM 与固定 Nature skill，真实完成 idea 拆解、创新候选、全流程写作、去防御性修订和 Figure Legends｜证据：PE-GLM-NATURE-001｜确认来源：用户本轮指令。
