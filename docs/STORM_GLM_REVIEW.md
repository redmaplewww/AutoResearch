# STORM + GLM-5.2 金属韧性断裂综述工作流

## 选择与边界

- 上游：[stanford-oval/STORM](https://github.com/stanford-oval/storm)。2026-08-23 实时快照为 31,109 Star、2,917 Fork；本地固定提交 `fb951af7744dab086e34962e9bc6fe878e145f83`，许可证为 MIT。
- 选择原因：STORM 的核心是多视角检索、资料组织、提纲和带引用长篇报告，适合综述；它不是自动实验优化循环。
- STORM 位于 Git 忽略的 `.external/storm`，不进入 AutoResearch 五 Agent registry，也不能改变 Gate、证据状态或发布权限。
- 文献输入只含 Crossref 题录和公开页面摘要。摘要允许机制级综合，不代表完成逐篇全文方法学复核。

## 安全接入

GLM-5.2 使用 `llm-api-config` 写入本地忽略文件，脚本只读取运行时环境；源码、语料、receipt 和 Git 历史均不保存密钥。STORM 的 `post_run()` 会落盘原始 LLM 调用历史，因此本工作流明确不调用它。忽略目录中的 STORM 中间过程只用于本机排错，跟踪目录仅保存稿件、提纲、来源映射、质量报告和脱敏 receipt。

## 隔离环境

已验证的外部环境使用 Python 3.12，并固定以下兼容组合：

- `dspy-ai==2.4.9`
- `litellm==1.79.3`
- `openai==1.109.1`
- `sentence-transformers==6.0.0`
- `transformers==4.57.6`

STORM 上游固定了较旧的 DSPy，但未固定 LiteLLM；当前 LiteLLM/OpenAI 最新组合与 DSPy 2.4.9 冲突，因此必须使用上面的兼容版本。

## 运行

```powershell
.\.venv\Scripts\python.exe scripts\build_review_corpus.py --min-sources 20
.\.external\storm\.venv\Scripts\python.exe scripts\run_storm_glm_review.py
```

运行器会执行 STORM 的研究、提纲和正文生成阶段，再由同一受管 GLM-5.2 对 STORM 草稿和固定摘要语料做中文综述定稿。最终引用编号来自确定性来源表，未知 URL、未知编号、主题缺失、占位符或类密钥文本会使质量 Gate 失败。

## 产物

- `02_literature/REVIEW_CORPUS.json`：题录、开放摘要、来源 URL、证据层级和 Crossref 更新记录状态。
- `05_writing/STORM_OUTLINE.md`：STORM 提纲。
- `05_writing/STORM_DRAFT.md`：STORM 引用草稿。
- `05_writing/MANUSCRIPT_REVIEW.md`：中文综述定稿及确定性参考文献。
- `05_writing/CITATION_SOURCE_MAP.json`：引用编号到 DOI/公开来源的映射。
- `05_writing/STORM_GLM_RECEIPT.json`：固定提交、模型、token 计数、参数和文件哈希，不含原始 prompt/response。
- `06_review/QUALITY_REPORT.*`：结构、引用、覆盖、占位符和秘密扫描结果。

这套检查不能证明每个综合句都完成了全文级语义蕴含验证，也不能替代材料科学专家审稿。若要投稿，下一阶段必须补授权全文、逐条 claim/locator 表、引用核验和人工 G8/G9 Gate。
