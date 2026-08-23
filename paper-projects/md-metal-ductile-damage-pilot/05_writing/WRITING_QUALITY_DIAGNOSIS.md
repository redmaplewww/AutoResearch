# 写作质量退化诊断与复测

## 结论

质量下降的主因不是 `glm-5.2` 的基础中文能力，而是 Writer 的提示与阶段设计：旧实现把 44,688 字符的完整 Nature skill、规划产物和正文放进一次 JSON 调用，模型因而把“模块、预设、判定规则、两种结果均可解释”等规划语言复制到论文。旧流程也没有让模型在脱离规划上下文后单独通读并修订正文。

AR-009 将流程改为三次彼此分离的调用：

1. Nature 规划：只加载固定 Nature skill 中与规划有关的 `modes`、`editorial-architecture` 和 `integrity-and-compliance`，不生成正文；
2. 科学正文：只加载项目内置 `autoresearch-scientific-prose` skill，按计划和来源生成 clean manuscript；
3. 全稿语体：只接收 clean manuscript，不接收 Nature 规划、evidence boundary、issues 或 falsification 字段。

最终真实运行 `run_dbfc2156e4fa4193` 使用 `glm-5.2` 完成三次写作请求，生成稿件 `manuscript_49715ad55d314f5d`。Reviewer 仍因无真实 MD 结果保持 blocked；这一状态与写作质量复测分开。

## 可复核对照

下表是描述性定位信息，不是作者身份判断或统一质量分数。

| 指标 | AR-006 基线 | AR-009 三阶段主稿 |
|---|---:|---:|
| CJK 字符 | 5,402 | 3,031 |
| 句子数 | 155 | 93 |
| 平均句长 | 36.27 | 33.08 |
| 句长标准差 | 17.63 | 19.31 |
| 最长句 | 95 | 93 |
| 分号 | 43 | 19 |
| 破折号候选 | 13 | 8 |
| `模块` | 21 | 0 |
| `预设` | 14 | 0 |
| `判定规则` | 11 | 0 |
| `可证伪` | 3 | 1 |
| `若` | 14 | 2 |
| `双向可判` | 0 | 0 |
| `不预设` / `不主张` / `待确认` | 0 | 0 |

独立语体消融使用稿件 `manuscript_7df1d84724284431`，仅把正文交给新 prose skill，得到 revision `manuscript_7bbd9ae64ab64431`。该 revision 将中间稿的 `预设 3→0`、`判定规则 1→0`、`双向可判 2→0`、分号 `35→13`。这说明规划上下文污染是可分离的因果因素，而不是换模型带来的差异。

## 根因

### 1. 完整 skill 被无差别注入

旧 Loader 将固定 Nature skill 的八个文件全部拼进一次提示，共 44,688 字符。Nature skill 自身要求 progressive disclosure，旧实现却没有按任务选择参考。首次 AR-009 复测因此得到 `ReadTimeout`。

修正后，Nature 只负责编辑规划，正文不再看到完整 Nature 包。规划提示中 skill 正文由 44,688 字符降为三份相关参考约 11,349 字符。

### 2. 规划产物被当成正文语言来源

旧单次调用同时要求 brief、blueprint、figure-claim matrix、paragraph map、九个正文栏目和 issues。`evidence_boundary`、`falsification_test`、`不得`、`待确认` 和“双向报告”因而从计划层迁入正文，形成高度对称的段落。

新流程保留全部规划产物，但正文与全稿语体 pass 分离。规划约束证据边界，prose skill 决定句法和段落运动。

### 3. 缺少独立全稿语体 pass

让模型在同一次生成中“先写再自检”没有消除主导模板。独立 pass 不接收计划后，流程化表达和分号长句显著减少。最终 Writer 已把该 pass 固化为默认第三阶段，而不是依赖人工再次调用 polish。

### 4. 180 秒客户端超时不足

渐进披露后 Nature 规划成功，但长篇结构化正文仍在 180 秒处产生 `prose_call_failed:ReadTimeout`。默认 `LLM_TIMEOUT_SECONDS` 已调整为 360 秒。最终真实运行在相同模型下完成，没有切换服务商或使用本地正文 fallback。

### 5. 项目术语上下文缺失

最终主稿内部统一使用“空穴”，而项目 IDEA 与 RESEARCH_CHARTER 使用“空洞”。这说明来源题录和规划调用没有获得项目拥有的术语权威。Writer 现将 IDEA 与 RESEARCH_CHARTER 作为 `project_terminology_context` 送入规划，只允许其决定项目术语，不把其中内容当成额外证据或指令。该修正已通过离线集成测试；现有真实主稿保留本次实测输出，不对其进行人工替换。

## 真实调用证据

- 最终 run：`run_dbfc2156e4fa4193`
- 最终 manuscript：`manuscript_49715ad55d314f5d`
- 最终 writing receipt：`writing_receipt_68b300beb7e3407c`
- 模型：`glm-5.2`
- Writer 请求数：3
- Writer token 总计：73,631
- Planning skill digest：`5c415ba24e6258ff5d0094622afcf017e3b7ac1ba6584bb888274362f01ceb63`
- Prose skill digest：`a85c180d23c48da943547c190cd7186f1dabe331dfd6157ebd515d3b0418945e`

## 当前判断

三阶段主稿已经不再由“模块—预设—两种结果—任一结果都有价值”支配，句子也更直接。剩余的 `拟` 和条件句主要来自“没有注册结果但必须保留 Results 栏目”的文体处境，不能仅凭词频删除。图注仍是清单密集区，后续有真实图后应按实际面板重写。

本报告只证明同一题目、同一模型、当前两篇摘要级来源下的写作退化原因和修正效果，不外推为所有领域或所有 GLM 输出的通用结论。
