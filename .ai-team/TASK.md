# Current Task

- ID: `AR-015`
- Title: `Integrate scientific-review workflow into the AutoResearch V2 frontend`
- Status: `active`
- Owner: `Codex`
- Next owner: `Codex`

## Goal

将 AR-013/AR-014 的任意主题 scientific-review 工作流正式接入 AutoResearch V2 项目工作台。用户在既有项目内直接输入主题和写作约束即可建立情境记忆、运行短综述、查看稿件与确定性质检；不得增加领域包选择器或把三个验收领域写入产品运行时。

## Acceptance scenarios

- [ ] AR-008 项目工作台与最新 scientific-review 后端在同一完整分支可安装、启动和构建。
- [ ] 论文写作工作区提供任意主题、目标、语言、读者、约束与运行模式输入，并调用正式 review-run API。
- [ ] 页面可查看运行历史、情境工作记忆、稿件正文、来源/引用与质量诊断，明确情境精确术语覆盖不控制 Gate。
- [ ] 生成入口只在受管 LLM 与项目 corpus 可用时运行；失败、超时和缺少语料均显示真实后端状态，不生成模板稿。
- [ ] 前后端合同测试、Python/前端检查、生产构建、宽屏与移动端浏览器旅程通过。
- [ ] Project-to-Act、repo-task-sync、diff 与秘密检查通过，并提交推送完整分支。

## Invariants

- 保持恰好五个业务 Agent；scientific-review 仍由 Writer Agent 进入进程内或独立服务。
- 不新增领域注册表、领域包选择、关键词路由或领域特定底层流程。
- 科学正文只由受管 LLM 生成；前端不得带演示正文、伪造引用或把 E0 预览数据当证据。
- 工作记忆是当前请求/项目情境，不是写作流程控制器；事实 grounding Gate 继续 fail-closed。
- 不读取、打印、提交 `.env.local`、密钥、鉴权头、原始 prompt 或原始 response。

## Decisions

- 以 `codex/ar-008-autoresearch-v2` 的项目级 Next.js 工作台为现有前端基线，提交级合入 AR-013 完整分支后适配，不另做演示页。
- scientific-review 能力放入既有“论文写作”工作区，并保留原报告→稿件版本链作为另一种写作入口。
- Web 使用版本化 `/api/v1` 代理；后端新增工作台适配合同和受控 artifact 内容返回，不暴露任意本地路径。
- 三领域只作为验收证据，不作为前端模板、下拉项或运行时配置。

## Completed

- 已确认最新后端分支干净，AR-014 三领域真实 GLM 验收完成。
- 已定位现有 V2 前端位于兄弟分支 `codex/ar-008-autoresearch-v2`，与最新分支共同基线为 `4051476`。
- 已开始提交级合入 V2 前端，并保留最新 scientific-review API/Application 修改。

## Pending

- 完成 AR-008 提交合入与治理账本冲突收敛。
- 实现 review-run 工作台 API、前端表单/运行详情与测试。
- 执行自动化、真实后端与浏览器宽屏/移动验收，提交并推送。

## Next step

完成 V2 前端提交合入，审计 review-run 现有持久化产物合同后实现前端适配。

## Verification

- [ ] `py -3.12 -m ruff check src tests scripts packages/scientific-review-service`
- [ ] `PYTHONPATH=src py -3.12 -m pytest -W error -q`
- [ ] `npm.cmd run lint && npm.cmd run typecheck && npm.cmd run test && npm.cmd run build`
- [ ] Backend/API and browser wide/mobile customer journey
- [ ] Root and paper-project Project-to-Act validate
- [ ] `node .ai-team/check.mjs --base codex/ar-013-contextual-domain-memory`
- [ ] `git diff --check` and tracked secret scan

## Handoff note

- From: `Codex`
- To: `Codex`
- Summary: AR-015 正在把任意主题 scientific-review 正式接入既有 AutoResearch V2 项目工作台。
