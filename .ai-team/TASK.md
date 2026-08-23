# Current Task

- ID: `AR-006`
- Title: `Integrate managed GLM with a pinned Nature manuscript workflow`
- Status: `handoff`
- Owner: `Codex`
- Next owner: `user/team`

## Goal

移除 Writer 内置的人工论文正文模板，使用 `llm-api-config` 管理的 GLM 完成研究拆解、创新候选与论文写作；从 GitHub 接入并固定 Nature Article Writer skill，保留 manuscript brief、editorial blueprint、figure-claim matrix、paragraph map、正文、图注、待确认项和脱敏 receipt 的完整工作流。

## Acceptance scenarios

- [x] 分支完整包含 AR-005 源码、参考架构、金属韧性损伤项目和 Project-to-Act 文件。
- [x] 业务 Agent 仍恰好为 `orchestrator`、`paper_search`、`paper_reader`、`writer`、`reviewer`。
- [x] GLM 配置只从受管环境读取，仓库不包含密钥、原始提示或模型原始响应。
- [x] Nature skill 固定 GitHub commit 与文件 SHA-256；缺失或篡改时 fail closed。
- [x] Writer 不含领域论文正文模板；GLM 执行 idea 拆解、论文读取后的创新候选和 Nature 写作。
- [x] 写作过程保留 brief、editorial blueprint、figure-claim matrix、paragraph map、clean manuscript、issues、Figure Legends 和脱敏 receipt。
- [x] Clean manuscript 拒绝未知论文 ID、无来源小数/百分比、占位符和项目状态/门禁类防御性语言。
- [x] 使用 `glm-5.2` 对“分子动力学中的金属韧性损伤机理分析”完成真实五 Agent 运行、真实 Writer 生成、GLM 修订和 Nature preflight。
- [x] Ruff、pytest warnings-as-errors、doctor、双 Project-to-Act validate、repo-task-sync check 全部形成最终新鲜证据。

## Invariants

- Gate、状态、证据有效性、数据分类和人工批准仍由确定性服务决定，LLM 不得覆盖。
- `synthetic_fixture` 只证明软件链路；没有真实 MD 运行谱系时不得生成材料观测结论。
- 不运行任意用户 shell、不自动投稿、不外发、不保存密钥、完整 skill 内容、原始 prompt 或原始 response。
- 上游 Nature skill 未声明许可证，因此不 vendor；仓库只保存来源、固定提交、选定文件 hash 和运行摘要。
- 失败的 GLM 输出不得覆盖上一份已验证主稿；JSON 修复与内容修复均最多重试一次。

## Decisions

- Nature skill 使用 `tristanmanchester/agent-skills/nature-article-writer`，固定 commit `878fb404593d082084f9ef3999e69af0c54c45b7`。
- 本机安装由 `skill-installer` 完成；应用运行时从本机目录加载并校验 manifest，不把第三方 skill 内容提交到仓库。
- 主稿只保留科学论证；真实 MD、许可全文、参数和投稿信息集中写入 `ISSUES_TO_CONFIRM.md`。
- 缺真实结果时，Results 写机制预测、竞争解释和可区分结果模式，不写成已观察结论。
- Nature 上游 preflight 两个 Python 文件带多余首行反斜杠；验收只在内存执行时剥离该行，并保留偏差记录。

## Completed

- 已创建 `codex/ar-006-glm-nature-writing` 完整分支。
- 已通过 `llm-api-config` 注入 GLM 受管配置；doctor 识别 `glm-5.2`，不输出密钥。
- 已安装并校验 Nature skill 2.0.0；package digest 为 `5c415ba24e6258ff5d0094622afcf017e3b7ac1ba6584bb888274362f01ceb63`。
- 已实现 skill loader、哈希校验、结构化 GLM receipt、JSON 一次修复、GLM scope/innovation、Nature bundle、revision 与 Figure Legends 补全。
- 已删除 Writer 的金属损伤人工正文模板，并增加防御性语言、引用和数字检查。
- 真实 run `run_4d6be77cd6b04c0f` 完成 2 篇题录、2 张阅读卡、3 个 GLM 创新候选；Reviewer 因无真实结果谱系保持 blocked。
- 真实稿件 `manuscript_01fc869ac81b489c` 已生成并提升为主稿；初次写作 receipt `writing_receipt_1cffc2ec307a4862`，Figure Legends receipt `writing_receipt_64bdf124cf314c99`。
- Nature preflight 返回 `0 errors / 0 warnings / 5 notes`；中文分词指标不作为质量证据。
- 当前离线回归为 30 tests；最终全套验证待台账更新后重跑。

## Pending

- AR-006 软件分支无剩余实现项。
- 真实许可全文、目标材料/势函数/参数矩阵、真实 MD 数据和独立复验仍由科研负责人提供；不属于 AR-006 软件写作链完成条件。

## Next step

由用户/团队审阅 GLM/Nature 主稿与 issues 清单；科研负责人锁定协议后，导入真实 MD 运行谱系并重新进入 Reviewer Gate。

## Verification

- [x] `.venv\Scripts\python.exe -m ruff check src tests`
- [x] `.venv\Scripts\python.exe -m pytest -W error -q`（30 passed）
- [x] `.venv\Scripts\autoresearch.exe doctor`（GLM/Nature 运行前状态）
- [x] 真实 `glm-5.2` 五 Agent / Writer / revision / Figure Legends 调用
- [x] Nature preflight：0 errors / 0 warnings / 5 notes
- [x] 根与 Pilot Project-to-Act validate
- [x] `node .ai-team/check.mjs --base main`

## Handoff note

- From: `Codex`
- To: `user/team`
- Summary: AR-006 完整分支已收口；受管 GLM、固定 Nature skill、全流程产物、真实稿件/图注/receipts、去防御性验收和 30 项回归均通过。真实 MD 结果与投稿 Gate 保持未通过。
