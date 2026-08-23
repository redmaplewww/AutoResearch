# 分子动力学中金属韧性断裂综述

这是 AR-007 的独立论文项目。固定版本 Stanford STORM 通过本地可追溯语料检索，调用受管 `glm-5.2` 完成多视角研究、提纲、带引草稿与中文综述定稿。

当前交付是“公开摘要证据范围内的本地综述稿”，不是全文系统综述或投稿版本：

- 22 个候选 DOI 中实际收录 21 条 Crossref 题录与公开摘要；1 条因摘要无法可靠抽取而排除；
- Crossref 在抓取时未给出这些条目的更新记录，但这不等于撤稿状态保证；
- 没有绕过付费墙，也没有把模型记忆、实验计划或 synthetic 数据写成材料事实；
- 结构/引用 Gate 已通过，中心 claim 已做摘要级人工交叉核对；全文方法、数值和统计质量仍待专家复核；
- 外部投稿、发布和发送保持关闭。

## 核心产物

- `02_literature/REVIEW_CORPUS.json`：21 条来源的题录、开放摘要、DOI、证据 URL 与状态边界。
- `05_writing/STORM_OUTLINE.md`：STORM 生成提纲。
- `05_writing/STORM_DRAFT.md`：STORM 检索后生成的带引草稿。
- `05_writing/MANUSCRIPT_REVIEW.md`：7,300 个中文字符的完整综述与 21 条参考文献。
- `05_writing/CITATION_SOURCE_MAP.json`：引用编号到 DOI/开放来源与摘要 hash 的确定性映射。
- `05_writing/STORM_GLM_RECEIPT.json`：模型、固定提交、参数、token、时长与 artifact hash；不含密钥、原始 prompt 或原始 response。
- `06_review/QUALITY_REPORT.*`：章节、主题、引用、占位符与类密钥检查。
- `06_review/CLAIM_AUDIT.md`：中心 claim 的摘要级语义抽查及未验收边界。

复现与上游说明见仓库 `docs/STORM_GLM_REVIEW.md`。项目状态、证据与 Gate 以本目录 `.project-to-act/` 为唯一事实源。
