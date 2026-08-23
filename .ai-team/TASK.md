# Current Task

- ID: `AR-011`
- Title: `Integrate the scientific-review workflow into the original backend`
- Status: `done`
- Owner: `Codex`
- Next owner: `User / frontend integrator`

## Goal

把 AR-010 已验证的科学综述能力正式接入 AutoResearch 原后端：Writer Agent 仍是唯一业务 Agent 入口，独立 Review Workflow Service 负责长耗时生成、比较、落盘和运行记录，Application、FastAPI、CLI 与旧验收脚本统一调用该服务，不再存在绕过后端的第二套编排。

## Acceptance scenarios

- [x] 新增受约束的 review-run 请求、状态和结果契约；项目内相对路径不得逃逸项目目录。
- [x] Review Workflow Service 复用 AR-010 生成/比较能力，持久化 pending/running/completed/failed 状态、审计事件、幂等键和产物索引。
- [x] Writer Agent 暴露 scientific-review 入口，Application 通过该 Agent 调用；业务 Agent 数仍恰好为五。
- [x] FastAPI 支持启动、查询和按项目列出 review run；CLI 支持启动与查询。
- [x] `scripts/run_agent_glm_review.py` 改为调用 Application 正式入口，不再自行实例化 LLM 或写产物。
- [x] 离线测试覆盖成功、失败、幂等冲突、路径越界、Writer 委派与真实 HTTP/CLI 边界。
- [x] 使用受管 GLM 从正式后端入口完成真实验收，并保存脱敏证据。
- [x] 文档、双 Project-to-Act 账本、repo-task-sync、测试、lint、doctor 和秘密检查通过。

## Invariants

- 仍恰好五个业务 Agent；Review Workflow Service 是 Writer Agent 的体裁服务，不是第六个 Agent。
- 基准稿只在候选稿落盘并通过引用校验后进入比较阶段，绝不进入生成 prompt。
- 科学正文只能由受管 GLM 生成；Codex 不手写正文或冒充模型输出。
- API 只接受项目内相对路径；不得把任意服务器文件路径暴露为读写能力。
- 失败必须保留可查询的运行状态和审计记录，不伪装成 completed。
- 不提交密钥、原始 prompt/response、第三方仓库、受限全文或 synthetic 材料结果。

## Decisions

- 采用“原后端内的独立 Review Workflow Service”适配方式：复用项目、SQLite、审计、Writer 身份和外部边界，但不强塞进面向原始研究的 LangGraph 主图。
- 第一版使用同步启动接口，与现有 `/runs` 行为一致；运行状态先于模型调用持久化，调用者可在完成或失败后查询。暂不宣称进程重启后自动续跑。
- 运行产物使用固定项目内位置，调用者只能选择受校验的 corpus/baseline 相对路径和 generate/compare 模式。
- 幂等键在正式调用前占位，避免重复触发高成本模型工作。

## Completed

- 已从已推送 AR-010 完整分支创建 `codex/ar-011-review-backend-integration`。
- 已确认缺口：Application 仅实例化低层服务，Writer Agent、API、CLI 未接入；旧脚本绕过后端直接创建 LLM 并写文件。
- 已完成能力分级与适配边界：D4 持久协作者、C2 自适应流程；确定性代码约束项目绑定、路径、状态、来源与门禁。
- 已实现正式调用链 `FastAPI/CLI -> Application -> WriterAgent -> ReviewWorkflowService -> AgentReviewService`，旧脚本已改走 Application。
- review run 成功、失败、审计、幂等/冲突、项目内路径和产物索引均已持久化并通过回归。
- 真实 `/review-runs` compare-only 验收触发两个全新受管 `glm-5.2` 编辑阶段，HTTP 201、持久化 GET 一致、五 Agent 不变。

## Pending

- 无 AR-011 必需项。durable queue、流式进度和进程重启续跑属于后续生产化任务；全文与专家 Gate 仍不在本任务范围。

## Next step

前端直接调用 `POST /review-runs` 与查询接口；若进入生产部署，再单独设计 durable worker，不把当前同步服务冒充队列。

## Verification

- [x] `py -3.12 -m ruff check src tests scripts`：pass
- [x] `PYTHONPATH=src py -3.12 -m pytest -W error -q`：50 passed
- [x] `PYTHONPATH=src py -3.12 -m autoresearch doctor`：ok；5 agents；review backend available
- [x] 正式 FastAPI/Application -> Writer Agent -> managed GLM acceptance：HTTP 201；2 fresh stages
- [x] 根与论文 Project-to-Act validate：zero issues
- [x] `node .ai-team/check.mjs --base codex/ar-010-agent-review-comparison`：valid
- [x] `git diff --check` 与 tracked secret scan：pass

## Handoff note

- From: `Codex`
- To: `User / frontend integrator`
- Summary: scientific-review 已正式纳入原后端 Writer/Application/API/CLI；真实 GLM HTTP 验收通过，当前边界为本地同步持久化服务。
