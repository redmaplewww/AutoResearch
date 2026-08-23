# Current Task

- ID: `AR-007`
- Title: `Run a pinned high-star STORM review workflow with managed GLM-5.2`
- Status: `done`
- Owner: `Codex`
- Next owner: `user/team`

## Goal

拉取并固定一个高 Star、以检索和长篇带引报告生成为核心的开源论文写作 Agent，通过 `llm-api-config` 安全接入 `glm-5.2`，实际生成一篇中文《分子动力学中金属韧性断裂》综述。综述必须区分已有文献结论、综合推断与研究空白，并保存可复核来源和脱敏运行证据。

## Acceptance scenarios

- [x] 依据实时 GitHub 元数据选择高 Star 方案，记录选择理由、固定提交、许可证和上游边界。
- [x] 上游 Agent 被拉取到本机隔离目录；第三方仓库、缓存和密钥不进入 AutoResearch Git 跟踪。
- [x] `glm-5.2` 只通过 `llm-api-config` 受管配置接入，应用和证据不保存密钥、原始 prompt 或原始 response。
- [x] 使用真实、可追溯的文献元数据建立综述 corpus；重复、撤稿/更正未知项和摘要级证据边界可见。
- [x] 上游 Agent 真实调用 GLM-5.2，产出完整中文综述，而不是沿用 AR-006 的研究设计稿或人工正文模板。
- [x] 综述覆盖韧性断裂机制、MD 建模、孔洞形核/长大/聚集、位错/孪晶/剪切局域化、应力状态/应变率/温度/微结构效应、多尺度衔接、局限与研究方向。
- [x] 关键文献陈述带可解析引用；不存在未知来源标识、伪造实验结果、空占位或把 synthetic fixture 写成材料事实。
- [x] 生成稿、来源清单、运行 receipt、质量报告和使用说明保存到独立论文项目目录。
- [x] 适用测试、配置诊断、秘密扫描、双 Project-to-Act 和 repo-task-sync 校验通过并记录真实结果。

## Invariants

- AutoResearch 业务 Agent 仍恰好五个；STORM 作为隔离的外部写作工具运行，不进入业务 Agent registry。
- Gate、证据有效性、状态转换和人工批准仍由确定性服务掌控；LLM 或 STORM 不能自行放行稿件。
- 不绕过付费墙；只使用开放元数据、开放摘要或用户授权全文，并标明证据层级。
- 不把检索摘要、模型生成、研究计划或 synthetic 数据写成真实 MD 观测。
- 不提交密钥、第三方仓库副本、模型原始请求/响应、完整受限全文或未声明许可证代码。
- 外部发送、投稿和发布保持禁用。

## Decisions

- 选择候选 `stanford-oval/storm`：GitHub 实时查询约 3.1 万 Star，核心能力是检索、观点组织、提纲和带引用长篇报告，适合综述且不以自动优化为核心。
- 不用 AI Scientist/AIDE 类自动实验优化循环；不把 AR-006 的 Nature 研究设计稿改名冒充综述。
- 先固定和审计 STORM，再决定使用其原生检索器或可追溯本地 corpus 适配器；缺少搜索密钥时不得降级为无来源生成。
- 综述作为独立论文项目保存，当前 AR-006 软件写作链和既有稿件保持不变。

## Completed

- 已确认 AR-006 的 GLM/Nature 产物是 2 篇摘要支撑的研究设计稿，不满足本次综述任务。
- 已通过 GitHub 实时比较 STORM、GPT Researcher、AI Scientist、AutoResearchClaw、PaperQA2、Agent Laboratory 与 Tongyi DeepResearch 的 Star 和定位。
- 已创建 `codex/ar-007-storm-glm-review` 分支并指定单一写入者。
- 已把 STORM 拉取到 Git 忽略的 `.external/storm`，固定提交 `fb951af7744dab086e34962e9bc6fe878e145f83` 并核验 MIT 许可证。
- 已解决 STORM/DSPy 与 LiteLLM/OpenAI SDK 的版本冲突，隔离环境导入检查通过。
- 已通过 `llm-api-config` 注入 `glm` 配置，并以 `glm-5.2` 完成真实 sentinel 连通调用；未输出或保存密钥。
- 已从 22 个候选 DOI 构建 21 条 Crossref 题录 + 公开摘要语料；1 条无法抽取的来源被显式排除，没有模型补写。
- 已实例化独立论文项目 `md-metal-ductile-fracture-review`，实现本地双语检索、引用映射和质量 Gate 的测试基线。
- 已运行真实 STORM 研究、提纲和带引草稿阶段，再由同一受管 GLM-5.2 在 21 条固定摘要上完成中文定稿。
- 已生成 7,300 个中文字符、254 次正文引用、21 个唯一来源的完整综述；15/15 主题覆盖、0 未知引用、0 占位、0 类密钥文本。
- 初次质量 Gate 因晶向 `[100]` 被误判为引用而失败；已增加晶向/引用歧义回归并确定性复验通过，没有改写材料事实。
- 已逐条查看 21 条摘要并记录 16 组中心 claim 的摘要级审计；全文/投稿级 G8/G9 保持阻断。
- Ruff、36 tests、doctor、秘密样式扫描与根/论文双 Project-to-Act 已通过；STORM commit/MIT/31,109 Star 快照复核一致。

## Pending

- 无。

## Next step

完成 repo-task-sync/commit 后交给用户质检综述；如需投稿级版本，再补授权全文、逐 claim locator 和材料领域专家审核。

## Verification

- [x] 上游 commit/license/Star 快照与本地 clone 校验：`fb951af...5f83`、MIT、31,109 Star、2,917 Fork。
- [x] 受管配置状态、GLM-5.2 连通性与脱敏 receipt：真实运行 560.897 s，9,026/26,510 prompt/completion tokens。
- [x] 综述结构、引用解析、来源覆盖、禁用语和秘密扫描：15/15、21/21、0 未知引用、0 占位、0 类密钥。
- [x] `.venv\Scripts\python.exe -m ruff check src tests scripts`。
- [x] `.venv\Scripts\python.exe -m pytest -W error -q`：36 passed。
- [x] `.venv\Scripts\autoresearch.exe doctor`：`ok=true`、业务 Agent 恰好 5、`glm-5.2` configured。
- [x] 根与论文项目 Project-to-Act `--validate`：均 zero issues。
- [x] `git diff --check` 与 `node .ai-team/check.mjs --base codex/ar-006-glm-nature-writing`：valid，9/9 functional progress。

## Handoff note

- From: `Codex`
- To: `user/team`
- Summary: AR-007 已完成摘要级本地交付；固定 STORM + 受管 GLM-5.2 生成了独立、可追溯的金属韧性断裂 MD 综述，全文/投稿 Gate 明确保留。
