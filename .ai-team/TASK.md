# Current Task

- ID: `AR-015`
- Title: `Integrate scientific-review workflow into the AutoResearch V2 frontend`
- Status: `done`
- Owner: `Codex`
- Next owner: `Codex`

## Goal

将 AR-013/AR-014 的任意主题 scientific-review 工作流正式接入 AutoResearch V2 项目工作台。用户在既有项目内直接输入主题和写作约束即可建立情境记忆、运行短综述、查看稿件与确定性质检；不得增加领域包选择器或把三个验收领域写入产品运行时。

## Acceptance scenarios

- [x] AR-008 项目工作台与最新 scientific-review 后端在同一完整分支可安装、启动和构建。
- [x] 论文写作工作区提供任意主题、目标、语言、读者、约束与运行模式输入，并调用正式 review-run API。
- [x] 页面可查看运行历史、情境工作记忆、稿件正文、来源/引用与质量诊断，明确情境精确术语覆盖不控制 Gate。
- [x] 生成入口只在受管 LLM 与项目 corpus 可用时运行；失败、超时和缺少语料均显示真实后端状态，不生成模板稿。
- [x] 前后端合同测试、Python/前端检查、生产构建、宽屏与移动端浏览器旅程通过。
- [x] Project-to-Act、repo-task-sync、diff 与秘密检查通过，并提交推送完整分支。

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
- 已合入 AR-008 V2 项目工作台的完整软件提交，并保留 AR-013/014 Writer、review-run 和情境记忆实现。
- 已在论文写作页增加任意主题表单、运行历史、情境/概念/结构、正文、比较和质量视图；原报告升级链保留。
- 已增加 `/api/v1/projects/{id}/review-runs` 与受控 artifact 读取，越界、未知键、缺 corpus 和缺模型均 fail-closed。
- 已用真实 `glm-5.2` 从页面运行：首次 180 秒超时保存并显示失败；600 秒重试复用情境完成 3,635 字符、40 引用、8 来源稿，全部 grounding 门禁通过。
- 已把模型/client/Next 代理超时对齐为 600/720/750 秒；页面刷新可恢复后端完成终态，不会自动重复生成。
- 已完成 1440×900 与 390×844 浏览器验收，两者无页面级横向溢出。
- 根 60 tests、前端 6 tests、独立包 2 tests、Ruff、lint/typecheck/build、npm production audit、wheel clean install、doctor 与双 Project-to-Act validate 通过。

## Pending

- 无 AR-015 范围内待办。生产级异步 worker、流式进度、认证和全文专家审核仍属于后续 Gate。

## Next step

用户在现有前端验收 scientific-review 写作台；如进入生产部署，单独实现 durable worker、认证与跨进程恢复。

## Verification

- [x] `py -3.12 -m ruff check src tests scripts packages/scientific-review-service`
- [x] `PYTHONPATH=src py -3.12 -m pytest -W error -q`（60 passed）
- [x] `npm.cmd run lint && npm.cmd run typecheck && npm.cmd run test && npm.cmd run build`（6 tests）
- [x] Backend/API and real GLM browser wide/mobile customer journey
- [x] Root and paper-project Project-to-Act validate（valid + strict_valid）
- [x] `node .ai-team/check.mjs --base origin/codex/ar-013-contextual-domain-memory`
- [x] `git diff --check` and tracked secret scan

## Handoff note

- From: `Codex`
- To: `Codex`
- Summary: AR-015 已把任意主题 scientific-review 正式接入既有 AutoResearch V2 项目工作台，并完成真实 GLM、失败恢复、宽屏/移动与完整分支验收。
