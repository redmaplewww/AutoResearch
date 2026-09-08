# 论文项目版本

## 当前版本

- 版本号：`0.5.3-standalone-review-service`
- 发布状态：内部本地综述稿；不可直接投稿
- 兼容性说明：固定 STORM commit、受管 `glm-5.2` 和 21 条 corpus；引用编号与该 corpus 顺序绑定
- 最后更新：2026-08-25

## 下一版本计划

- 目标版本：`0.6.0-fulltext-reviewed`
- 计划内容：授权全文、稳定 locator、逐 claim 核验、争议/冲突分析与材料领域专家意见
- 发布条件：PF-009 完成，G8 通过；仍不代表已经外部投稿

## 版本路线

| 版本 | 内容 | Gate |
|---|---|---|
| `0.1.0-charter` | idea、范围、证据策略 | G0–G2 |
| `0.2.0-literature` | 21 条公开摘要 corpus | G3 |
| `0.4.0-storm-draft` | STORM 研究、提纲、带引草稿 | G4/G7-draft |
| `0.5.0-abstract-review` | GLM 中文定稿、引用 Gate、摘要级 claim 审计 | G7 |
| `0.6.0-fulltext-reviewed` | 全文 locator 与领域专家复核 | G8 |
| `1.0.0-local` | 目标期刊适配后的本地交付 | G8 |
| `1.1.0-submitted` | 可选投稿结果 | G9 + H3 |

## 版本历史

- `0.5.4-contextual-memory-review`｜2026-08-27｜通用 Writer 根据本项目 topic+corpus 生成情境、动态目录和摘要级候选；核心领域 profile 已移除｜证据：PR-E09｜限制：公开摘要级，全文 G8/G9 阻断。

- `0.5.3-standalone-review-service`｜2026-08-25｜scientific-review 独立 wheel/ZIP/FastAPI/CLI 与原 Writer HTTP 适配；干净安装及真实 GLM HTTP 验收｜证据：PR-E08｜限制：专用虚拟环境、同步执行，全文 G8/G9 阻断。
- `0.5.2-review-backend-integrated`｜2026-08-24｜scientific-review 正式接入原后端 Writer/Application/API/CLI；状态/失败/审计/幂等和路径约束通过，真实 HTTP 调用 GLM 验收｜证据：PR-E07｜限制：同步单进程；全文 G8/G9 阻断。
- `0.5.1-agent-review-comparison`｜2026-08-23｜内部 Writer 摘要级综述与指定 STORM 基准比较｜6,303 中文字符、21 条来源、门禁 PASS、盲评 4/1/1｜证据：PR-E06｜限制：模型评估不是专家审核，G8/G9 阻断。
- `0.5.0-abstract-review`｜2026-08-23｜本地摘要级综述｜7,300 中文字符、21 条来源、结构/引用 PASS、中心 claim 摘要级抽查｜证据：PR-E01–PR-E04｜限制：未全文审核。
- `0.4.0-storm-draft`｜2026-08-23｜真实 Agent 草稿｜固定 STORM 调用受管 GLM-5.2 完成研究、提纲和带引草稿｜证据：PR-E02。
- `0.2.0-literature`｜2026-08-23｜摘要 corpus｜22 个候选收录 21 个，1 个失败显式记录｜证据：PR-E01。
