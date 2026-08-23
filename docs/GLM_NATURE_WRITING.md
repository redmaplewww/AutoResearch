# GLM + Nature 写作链

AutoResearch 的 Writer 不再内置论文正文模板。科学内容由受管 GLM 生成，应用层只负责装配来源、加载经校验的写作技能、保存中间产物，并执行确定性证据检查。AR-009 将编辑规划与科学语体分离，避免规划话术直接迁入正文。

## 依赖与来源

- 模型配置：通过本机 `llm-api-config` 注入 `.env.local`；源码、日志和项目文件不保存密钥。
- 当前实测模型：`glm-5.2`，OpenAI-compatible 边界。
- 写作技能：[tristanmanchester/agent-skills/nature-article-writer](https://github.com/tristanmanchester/agent-skills/tree/878fb404593d082084f9ef3999e69af0c54c45b7/nature-article-writer)
- 固定提交：`878fb404593d082084f9ef3999e69af0c54c45b7`
- 技能版本：`2.0.0`
- 许可状态：上游仓库没有声明许可证，因此代码库不复制该技能正文；运行时只从本机安装目录加载，并依据 `src/autoresearch/resources/nature_article_writer.json` 校验固定文件哈希。
- 正文技能：项目内置 `src/autoresearch/resources/autoresearch_scientific_prose/SKILL.md`，由现有 Nature、academic-humanizer 与 avoid-overkill 规则提炼而来；它只约束中文科研正文的句法、段落运动、术语一致性和全稿复核，不提供领域结论或论文模板。

本机安装由 Codex 的 `skill-installer` 完成。`autoresearch doctor` 会给出可用状态、固定提交和整体摘要哈希，不输出技能正文或模型密钥。

## 保留的研究与写作流程

一次标准运行按以下顺序执行：

1. Orchestrator 调用 GLM 拆解 idea，生成研究问题、变量、可证伪条件、文献问题、创新比较轴和检索式。
2. Paper Search 登记真实题录并去重；无真实记录时停止。
3. Paper Reader 从授权全文或摘要生成可定位阅读卡；GLM 基于这些卡片形成假设级创新候选和反证实验。
4. Writer 的 Nature 规划调用只选取固定 skill 中的 `modes.md`、`editorial-architecture.md` 和 `integrity-and-compliance.md`，生成 manuscript brief、editorial blueprint、figure-claim matrix、paragraph map 与 issues；完整已固定 skill 仍校验并保留摘要哈希，但不再无差别注入提示。
5. 正文调用只加载项目内置 `autoresearch-scientific-prose` skill，根据规划和来源生成 clean manuscript，不把 Nature 全包当作语言模板。
6. 全稿语体调用只接收 clean manuscript 与正文 skill，不接收规划、issues、门禁或 falsification 字段；它修正机械对称、模块化套语、分号堆叠和项目过程泄漏。
7. 应用层拒绝新增无来源小数或百分数、未知 `paper_*` 引用、缺失 Nature 必需章节以及项目状态、占位符和门禁类防御性话术。
8. Reviewer 独立依据证据与结果谱系决定是否可以进入 reviewed/release 状态；GLM 不能覆盖 Gate。

规划、正文和全稿语体是三个真实模型请求，receipt 记录 `workflow=split_plan_then_prose`、两类 skill 摘要与每次请求的脱敏 usage。长篇正文默认超时为 360 秒；失败输出不会覆盖上一份已验证主稿。

## 分支内产物

实例项目 `paper-projects/md-metal-ductile-damage-pilot/05_writing/` 保留：

- `MANUSCRIPT_BRIEF.md`
- `EDITORIAL_BLUEPRINT.md`
- `FIGURE_CLAIM_MATRIX.md`
- `PARAGRAPH_MAP.md`
- `MANUSCRIPT_DRAFT.md`
- `ISSUES_TO_CONFIRM.md`
- `LLM_WRITING_RECEIPT.json`
- `LLM_FIGURE_LEGENDS_RECEIPT.json`
- 版本化 GLM 修订稿
- `WRITING_QUALITY_DIAGNOSIS.md`
- `WRITING_QUALITY_REPORT.json`

receipt 只保存 provider、model、request ID、token usage、skill 提交与摘要哈希，不保存提示词和模型原始响应。

## 已知边界

当前 Pilot 的两条论文记录来自 OpenAlex，带 DOI，但只使用公开题录和摘要；它们不能代替许可全文综述。当前主稿是由 `glm-5.2` 经三阶段技能链生成的完整研究设计稿，包含机制预测、竞争解释、方法、Figure Legends 和参考文献；真实 MD 结果仍须通过带 checksum 的运行谱系进入 Reviewer，不能从设计稿推导或补写。

AR-009 的真实运行 `run_dbfc2156e4fa4193` 完成 3 次 Writer 请求并生成 `manuscript_49715ad55d314f5d`。基线与新稿的描述性对照、超时记录、消融 revision 和根因判断见 `05_writing/WRITING_QUALITY_DIAGNOSIS.md`。最终实测稿仍把项目术语“空洞”写成“空穴”；随后实现已把 IDEA 与 RESEARCH_CHARTER 作为仅限术语的上下文送入规划，并通过离线集成测试，但没有把该后置修正冒充已重新生成的真实稿。

上游 `nature_preflight.py` 与 `prose_metrics.py` 在固定提交中各含一个多余的首行反斜杠。验收时在内存加载阶段只剥离该坏首行，没有修改本机技能文件。预检对当前中文稿返回 `0 errors / 0 warnings / 5 notes`；notes 为晶向方括号误识别、作者贡献、竞争利益、基金和最终引用样式等投稿端事项。
