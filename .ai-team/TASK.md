# Current Task

- ID: `AR-006`
- Title: `Build the AutoResearch evidence-aware research workbench`
- Status: `handoff`
- Owner: `Codex`
- Next owner: `user/team`

## Goal

交付一个可运行、响应式的 AutoResearch 前端工作台，把 idea 交流、论文搜集、论文阅读、论文写作与实时修改组织成一条可见的证据链。前端必须复用现有 FastAPI/Application Service 合同，明确区分真实 API 数据、浏览器本地草稿和界面预览数据，不得把 UI 状态冒充科研结论、Gate 通过或生产集成。

## Acceptance scenarios

- [x] Next.js 使用已修复 CVE-2025-55182 的版本，独立安装、开发和生产构建命令可运行。
- [x] 桌面端提供项目栏、五阶段证据脊柱、主工作区和证据检查器；移动端无横向溢出且关键操作可触达。
- [x] Idea 工作台可记录交流、创建项目并通过现有 `/projects`、`/runs` 合同启动研究；失败和 blocked 结果有明确状态。
- [x] 论文搜集界面支持检索过滤、题录队列和 seed paper 编辑；启动 run 时通过既有合同提交，不伪造外部检索成功。
- [x] 论文阅读界面支持文献切换、摘要/定位信息、阅读笔记和证据限定问答；未连接 API 时返回可行动的未发送状态。
- [x] 写作界面支持章节导航、实时编辑、字数统计、浏览器本地自动保存、版本快照和受控修订请求；本地保存不显示为服务端同步。
- [x] 审核界面展示 Gate、证据覆盖、缺口、审计事件和定向修订入口，不允许 UI 绕过人工批准或确定性 Gate。
- [x] 前端至少覆盖 loading、empty、error、success/blocked 状态，并通过 lint、typecheck、单元测试和生产构建。
- [x] 使用真实本地浏览器验证宽屏与移动视口的布局、关键交互和无水平溢出，并保留截图证据。
- [x] Python 回归、doctor、Project-to-Act validate 与 `node .ai-team/check.mjs --base main` 通过，协作账本与代码同一提交。

## Invariants

- 保持恰好五个业务 Agent；前端阶段、证据检查器、自动保存和 API 适配层都不是新 Agent。
- UI 只调用受支持的 HTTP/Application Service 边界，不自行实现 Gate、状态转换或人工批准。
- `synthetic_fixture`、界面预览和浏览器 localStorage 只证明交互路径，不能展示为真实论文、真实 MD 结果或服务端已同步。
- 证据不足、API 不可达、unknown、blocked、denied 与成功必须视觉和语义上分开。
- 不提交密钥、`.env.local`、原始模型响应、许可不明全文或外部论文副本。
- 原工作树中的未提交 LLM/阅读/写作改动属于用户；AR-006 在独立 worktree 中实现，不覆盖或携带这些变更。

## Decisions

- 从 AR-005 已提交快照 `ca00cbb` 创建独立分支 `codex/ar-006-research-workbench`，避免污染原工作树的未提交后端修改。
- 使用 Next.js 16.3.2 + React 19 + TypeScript；该 Next.js 版本高于 CVE-2025-55182 的 16.0.7 修复线。
- 视觉方向为“研究台账 × 编辑工作台”，以五阶段“证据脊柱”作为签名交互；采用石墨/纸张色和单一青色操作强调。
- 参考 AI-Scientist、STORM、PaperQA、GPT Researcher 与 Open Deep Research 的阶段/证据/阅读模式，只吸收信息架构，不复制代码或视觉。
- 初版通过同源 `/backend/*` 代理连接默认 `http://127.0.0.1:8010`；连接失败时保留明确的离线预览和浏览器草稿状态。

## Completed

- 已读取 AGENTS、PROJECT、TASK、repo-task-sync 与 Project-to-Act 账本，确认 M13 Web UI 是待开发范围。
- 已完成 GitHub 定向参考调研并确定前端信息架构与视觉方向。
- 已隔离原工作树的用户修改并建立 AR-006 独立工作树。
- 已交付 Next.js 16.3.2 五阶段工作台、证据脊柱、三栏研究台、移动端底部阶段栏和证据抽屉。
- 已接通 `/health`、`/projects`、`/runs`、论文问答、稿件读取与 revision；E0 题录不提交，blocked/unknown/错误状态分开。
- 已实现章节实时编辑、浏览器 localStorage 自动保存、版本快照、字数/引用/缺口统计和受控修订入口。
- 已完成 3 个前端交互测试、Next 生产构建、26 个 Python 回归、doctor、Project-to-Act 校验和真实隔离 HTTP 客户旅程。
- 已在 1440×1000 与 390×844 浏览器视口确认 0 px 横向溢出，并保存生产模式截图。

## Pending

- AR-006 本地单用户前端无剩余实现项。
- 平台级后续仍需受控论文/稿件/审核列表 API、流式 run 事件、认证、协作和生产托管；真实 corpus/MD Gate 保持未通过。

## Next step

由用户/团队审阅研究工作台；下一前端任务应先补后端列表/流式事件与认证合同，再扩展跨项目和多人协作界面。

## Verification

- [x] `npm.cmd run lint`
- [x] `npm.cmd run typecheck`
- [x] `npm.cmd run test`
- [x] `npm.cmd run build`
- [x] `.venv\\Scripts\\python.exe -m ruff check src tests`
- [x] `.venv\\Scripts\\python.exe -m pytest -W error -q`
- [x] `.venv\\Scripts\\autoresearch.exe doctor`
- [x] Root Project-to-Act `--validate`
- [x] Browser wide/mobile validation and screenshots
- [x] `node .ai-team/check.mjs --base main`

## Handoff note

- From: `Codex`
- To: `user/team`
- Summary: AR-006 五阶段本地研究工作台已收口；真实 API、blocked Gate、本地草稿、宽屏/移动端和全仓回归均有证据。认证/协作/生产部署与真实论文结论未虚报完成。
