# 论文项目版本

## 当前版本

- 版本号：`0.1.0-software-pilot`
- 发布状态：本地软件纵切可复核；不是科研结果版本，也不可投稿
- 兼容性说明：Python 3.12、SQLite、五 Agent AutoResearch；执行 Profile 为 `metal_ductile_damage_v1`
- 最后更新：2026-08-23

## 下一版本计划

- 目标版本：`0.2.0-md-evidence`
- 计划内容：许可全文、真实 MD 轨迹衍生观测、环境/seed/势函数版本、独立复验和人工 ReadingCard。
- 发布条件：G3–G6 通过；真实结果与 synthetic fixture 在数据、证据和稿件中完全分离。

## 版本路线

| 版本 | 内容 | Gate |
|---|---|---|
| `0.1.0-software-pilot` | 领域范围、真实 LLM、RunManifest、synthetic 计算与阻断稿件 | 软件 Gate |
| `0.2.0-md-evidence` | 许可全文、真实 MD 输入与独立复验 | G3–G6 |
| `0.3.0-draft` | 真实结果稿、claim audit、引用一致性 | G7 |
| `1.0.0-local` | 人工审核通过的本地复现包 | G8 |
| `1.1.0-submitted` | 可选外部投稿 | G9 + H3 |

## 版本历史

- `0.1.0-software-pilot`｜2026-08-23｜AR-009 写作质量更新｜新增项目 prose skill，按需披露 Nature 规划参考，拆分三阶段 GLM 写作并保留真实质量诊断｜证据：PE-WRITE-QUALITY-001｜Gate：写作质量软件链 PASS，真实科研 G3–G8 未通过。
- `0.1.0-software-pilot`｜2026-08-23｜稿件内容更新｜在不改变软件/科研 Gate 的前提下，将缺口稿扩为完整研究论述稿与结果落位提纲｜证据：PE-WRITE-001｜Gate：论文框架 PASS，真实科研 G3–G8 未通过。
- `0.1.0-software-pilot`｜2026-08-22｜本地可复核｜受管 LLM、真实题录、M08 deterministic execution、synthetic 边界和 Reviewer 打回已验证｜证据：PE-M08-001、PE-LLM-001、PE-HTTP-001｜Gate：软件 Pilot PASS，科研 G3–G8 未通过。
- `0.1.0-software-pilot`｜2026-08-23｜GLM/Nature 写作更新｜Writer 不再含人工论文模板；受管 `glm-5.2` 应用固定 Nature skill 生成完整工作流和主稿｜证据：PE-GLM-NATURE-001｜Gate：写作链 PASS，真实科研 G3–G8 未通过。
