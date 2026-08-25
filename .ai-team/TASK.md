# Current Task

- ID: `AR-012`
- Title: `Package scientific review as an independently deployable writing service`
- Status: `done`
- Owner: `Codex`
- Next owner: `Codex`

## Goal

把 AR-011 已正式接入原后端的 scientific-review 写作模块单独封装为可安装、可启动、可独立持久化的服务包，同时让原 AutoResearch Writer 可按配置选择进程内服务或兼容 HTTP 远程服务。交付源码、wheel/ZIP、运行手册、离线合同测试和真实受管 GLM HTTP 验收。

## Acceptance scenarios

- [x] `packages/scientific-review-service` 形成独立 Python distribution，不依赖 LangGraph 或五 Agent 主运行时即可安装。
- [x] 独立服务提供 health、启动 review run、查询 run、按项目列出 run 的 HTTP 合同，以及 doctor/serve/run/status CLI。
- [x] 独立包携带 scientific-review skill 和所需最小核心模块，继续执行 corpus、引用、数字、主题、路径和基准隔离门禁。
- [x] 原 AutoResearch 通过 `AUTORESEARCH_REVIEW_SERVICE_URL` 可切换远程适配器；未配置时保持现有进程内行为和恰好五个业务 Agent。
- [x] 远程请求具有超时、HTTP 错误、合同校验、幂等冲突和不可用状态测试，不把配置等同于健康。
- [x] wheel 与 ZIP 可构建，并在干净虚拟环境完成安装、导入、doctor 和 HTTP smoke。
- [x] 安装后的独立服务通过真实 HTTP 调用受管 `glm-5.2` 完成 bounded live acceptance，保存脱敏证据。
- [x] 根测试、独立包测试、Ruff、doctor、Project-to-Act、repo-task-sync、diff 与秘密检查通过。

## Invariants

- 独立写作服务不是第六个业务 Agent；原后端仍由 Writer Agent 作为唯一写作入口。
- 科学正文只能由受管 LLM 生成；Codex 不手写正文或冒充模型产物。
- 基准稿不得进入生成 prompt；只在候选落盘并通过门禁后进入比较。
- API 只接受项目内规范化相对路径；服务不开放任意服务器文件读写。
- 独立包从环境读取 LLM 配置，不提交或输出密钥、鉴权头、原始 prompt/response。
- offline/configured/healthy 必须区分；未真实调用不得显示 provider healthy。
- 当前同步运行不冒充 durable queue、流式进度或进程重启自动续跑。

## Decisions

- 采用独立 distribution + 独立 FastAPI 进程；原后端通过兼容 HTTP client 选择性调用，不复制 Writer Agent 身份。
- 为减少逻辑漂移，wheel 在构建时打入经过原后端测试的最小 `autoresearch` review core，而不是另写一套生成算法。
- 独立服务沿用 `/review-runs` 合同和 SQLite/project-folder artifact 语义，便于现有前端和原后端无损切换。
- 能力模式为 D4/C2，但本版只宣称同步持久化；跨重启自动恢复仍不在范围。

## Completed

- 已从推送的 AR-011 提交 `10570b9` 创建 `codex/ar-012-standalone-review-service`。
- 已确认 AR-011 的生成、比较、状态、审计、幂等、路径和真实 GLM 证据可作为封装基线。
- 已确定 package/HTTP client 双边界，不改变五 Agent 主图。
- 已实现 `autoresearch-scientific-review` 0.1.0 wheel/ZIP、FastAPI、CLI、独立 SQLite/project storage 与能力合同。
- 已实现原后端 `RemoteReviewWorkflowClient`；默认进程内，配置 URL 后由原 Writer 远程调用。
- 已完成 54 个根测试、2 个包测试、Ruff、双账本 validate、doctor、CRC 与 clean venv 安装；clean venv 无 LangGraph。
- 已用最终 wheel 启动真实 HTTP 服务，经原 FastAPI/Writer 调用受管 `glm-5.2` 完成两个新鲜 compare-only 编辑阶段；脱敏证据为 `evidence/AR012_STANDALONE_REVIEW_LIVE.json`。

## Pending

- 无；认证/TLS、durable queue、流式进度和进程重启续跑明确不在本任务范围。

## Next step

由下一负责人从推送提交部署独立 wheel，使用专用虚拟环境，并在原后端配置 `AUTORESEARCH_REVIEW_SERVICE_URL`。

## Verification

- [x] `py -3.12 -m ruff check src tests scripts packages/scientific-review-service`
- [x] `PYTHONPATH=src py -3.12 -m pytest -W error -q`（54 passed）
- [x] `PYTHONPATH=src;packages/scientific-review-service/src` 独立包 pytest（2 passed）
- [x] clean venv wheel/ZIP install + doctor + HTTP smoke；未安装 LangGraph
- [x] installed service -> real HTTP -> managed GLM acceptance（HTTP 201；2 fresh stages）
- [x] 根与论文 Project-to-Act validate（均 valid，0 issues）
- [x] `node .ai-team/check.mjs --base codex/ar-011-review-backend-integration`
- [x] `git diff --check` 与 tracked secret scan

## Handoff note

- From: `Codex`
- To: `Codex`
- Summary: AR-012 已完成独立服务包、原 Writer 远程适配、最终 wheel/ZIP、clean install 与真实 managed GLM HTTP 验收；下一负责人可直接部署。
