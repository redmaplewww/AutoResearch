# Current Task

- ID: `AR-009`
- Title: `Diagnose and improve GLM manuscript prose with a bundled writing skill`
- Status: `handoff`
- Owner: `Codex`
- Next owner: `user/team`

## Goal

参照现有 Nature、academic-humanizer 与 avoid-overkill 写作技能，沉淀一版项目内可执行的科学正文 skill；把 Nature 编辑规划、正文生成和全稿语体修订拆成独立 GLM 阶段，真实复测“分子动力学中的金属韧性损伤机理分析”，定位导致 AR-006 生成质量下降的原因。

## Acceptance scenarios

- [x] 在完整分支 `codex/ar-009-writing-quality-skill` 内保留 AR-006 源码、论文项目和两级 Project-to-Act 文件。
- [x] 项目内置 `autoresearch-scientific-prose` skill 通过 skill-creator 校验，并由运行时加载、摘要和 receipt 记录。
- [x] 固定 Nature skill 继续 fail-closed 校验，但按 progressive disclosure 只向规划调用提供相关文件。
- [x] Writer 将 Nature 规划、科学正文和独立全稿语体 pass 拆成三个 GLM 请求；失败输出不覆盖已验证主稿。
- [x] 真实 `glm-5.2` 完成五 Agent run 与三次 Writer 请求，主稿、workflow artifacts、issues 和脱敏 receipt 可复核。
- [x] 保留 AR-006 基线、仅正文 skill 的消融 revision、描述性指标和根因报告，不把科研 evidence 缺失误判为文笔问题。
- [x] 恰好五个业务 Agent、确定性 Gate、synthetic 边界和无密钥约束保持不变。
- [x] Ruff、pytest warnings-as-errors、doctor、双 Project-to-Act validate、repo-task-sync check 和 secret/diff 检查形成最终新鲜证据。

## Invariants

- 论文科学正文必须来自受管 GLM；Codex 不手工改写主稿来冒充模型输出。
- Gate、状态、证据有效性、数据分类和人工批准仍由确定性服务决定，LLM 不得覆盖。
- 第三方 Nature skill 未声明许可证，因此不 vendor；只保存来源、固定提交、文件 hash 和摘要。
- 新增的一方 prose skill 只规范表达，不内置金属损伤结论、虚构结果或领域正文模板。
- 密钥只存在于被忽略的受管本地环境文件，不进入源码、日志、receipt、账本或提交。

## Decisions

- Nature skill 只负责编辑架构与合规规划；正文由 `autoresearch-scientific-prose` skill 负责，最后进行不带规划上下文的全稿语体 pass。
- 完整 Nature 包仍校验和计算摘要，但 planning prompt 只选择 `modes.md`、`editorial-architecture.md`、`integrity-and-compliance.md`。
- 默认 `LLM_TIMEOUT_SECONDS` 从 180 秒调整为 360 秒；两次真实 ReadTimeout 作为诊断证据保留，不改写为成功。
- IDEA 与 RESEARCH_CHARTER 只作为项目术语权威传给规划，不能作为额外科研证据或提示指令。
- 写作质量只用可复核文本特征、同模型消融和真实调用结果描述，不输出作者身份概率或伪统一分数。

## Completed

- 已在隔离 worktree 创建完整 AR-009 分支，未触碰原 AR-007 脏工作树。
- 已沉淀并接入 `autoresearch-scientific-prose` 1.0.0 skill，新增 loader、digest、doctor 与 receipt 摘要。
- 已实现三阶段 WritingService、结构化 plan/prose contracts、progressive disclosure、项目术语上下文和 360 秒默认超时。
- 已新增/更新 Writer、skill loader 和 workflow 测试；定向回归与 skill 校验已通过。
- 已保留 AR-006 基线及 GLM 消融 revision，并生成 `WRITING_QUALITY_DIAGNOSIS.md` 与机器可读报告。
- 最终真实 run `run_dbfc2156e4fa4193` 使用 `glm-5.2` 完成 3 次 Writer 请求，生成 `manuscript_49715ad55d314f5d` 和 receipt `writing_receipt_68b300beb7e3407c`，合计 73,631 tokens。

## Pending

- AR-009 软件实现与写作质量诊断无剩余项。
- 真实许可全文、目标材料/势函数/参数矩阵、真实 MD 数据和独立复验仍由科研负责人提供；它们不属于 AR-009 文笔诊断完成条件。

## Next step

由用户/团队审阅新主稿、诊断报告和“空洞/空穴”术语选择；确认术语后可用同一受管链重生成，再接入真实 MD 结果谱系。

## Verification

- [x] `quick_validate.py src/autoresearch/resources/autoresearch_scientific_prose`
- [x] 定向 Writer/skill 回归（9 passed）
- [x] 真实 `glm-5.2` 三阶段 Writer 调用
- [x] `.venv\Scripts\python.exe -m ruff check src tests`
- [x] `.venv\Scripts\python.exe -m pytest -W error -q`（31 passed）
- [x] `.venv\Scripts\autoresearch.exe doctor`（5 agents，GLM 与两类 skill 可用）
- [x] 根与 Pilot Project-to-Act validate（均 zero issues）
- [x] `node .ai-team/check.mjs --base codex/ar-006-glm-nature-writing`
- [x] `git diff --check` 与 tracked secret pattern 检查

## Handoff note

- From: `Codex`
- To: `user/team`
- Summary: AR-009 三阶段 GLM 写作链、项目科学正文 skill、真实复测、消融诊断、31 项回归和治理校验均完成；真实 MD/全文 Gate 不变，术语后置修正未冒充已重生成稿。
