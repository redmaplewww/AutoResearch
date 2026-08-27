# Current Task

- ID: `AR-013`
- Title: `Replace domain-controlled writing with contextual research memory`
- Status: `done`
- Owner: `Codex`
- Next owner: `Codex`

## Goal

把 AutoResearch 从“内置领域包决定写作流程”重构为真正的跨领域研究 Agent：用户提交任意研究 idea 后，Writer 根据 idea、项目约束和当前 corpus 动态形成版本化的工作记忆/情境记忆，并据此规划、写作、修订和审核。新增领域不需要选择、安装或修改领域包，也不得修改底层源码才能开始工作。

## Acceptance scenarios

- [x] review API/CLI 明确接收并持久化 topic、目标、语言和可选写作约束；未知字段 fail-closed，不再静默丢弃。
- [x] Writer 从 topic + corpus 生成 `ResearchContextMemory`，其中包含中心问题、概念、术语、比较轴、建议章节和证据边界；该记忆是可重建、可覆盖的项目情境，不是控制平面的领域包。
- [x] 规划、草稿、全稿修订、coverage 检查和比较都消费当前 context memory；通用核心不固定 MD、金属、孔洞、位错、FCC/BCC 或固定领域章节。
- [x] 通用 scientific-review skill 只规定跨文献论证、证据、引用和文风；领域内容由当前项目材料和模型判断形成。
- [x] 研究执行合同不再把 `MetalDamageAnalysisInput` 暴露为唯一公共输入；通用运行可登记任意 schema/payload 的来源绑定结果，不声称自动理解任意数值数据。
- [x] 既有 MD 综述可直接运行且保留质量；另一个无关领域可用同一 API、同一 wheel、同一运行时直接开始，不安装或切换领域包。
- [x] 独立 wheel/ZIP 不携带领域控制包；原后端进程内/远程模式和恰好五个业务 Agent 保持兼容。
- [x] 双领域离线合同测试、真实受管 LLM 双领域 HTTP 验收、Ruff、doctor、双账本、repo-task-sync、秘密和 diff 检查通过。

## Invariants

- 领域知识是由用户输入、当前 corpus 和已确认约束形成的工作记忆/情境记忆；它不能授予权限、覆盖证据 Gate 或决定底层工具权限。
- 不按关键词选择领域包，不要求用户预先声明领域，不把未知领域自动降级到 MD 或其他默认领域。
- 模型决定研究问题、术语、比较轴、章节和论证顺序；确定性代码只执行身份、项目路径、schema、来源 ID、引用、数字、状态、预算、幂等和审计约束。
- scientific-review 仍由 Writer Agent 拥有，不增加第六个业务 Agent。
- 科学正文只能由受管 LLM 生成；Codex 不手写正文或冒充模型产物。
- 基准稿不得进入生成 prompt；只在候选落盘并通过门禁后比较。
- 不把通用 payload 登记写成已执行实验或已理解任意领域数据；外部执行工具需独立证据。
- 不提交密钥、鉴权头、原始 prompt/response 或未授权全文。

## Decisions

- 取消“领域包控制工作流”路线；不建立新的 domain registry、关键词 router 或需要人工切换的插件层。
- 引入 `ResearchContextMemory`：由模型根据本次 topic、项目约束与 corpus 生成，保存来源 hash、版本、术语、比较轴、章节建议和证据边界；请求变化后重建。
- 写作策略仍区分综述与其他文体，但领域不是策略类型；本任务只重构 scientific-review，不扩建无关文体框架。
- 保留通用确定性 Gate，领域 coverage 由 context memory 中的概念集合驱动；模型不得用情境记忆补造来源事实。
- 公共执行输入改为通用、来源绑定的结构化结果登记；既有 MD 确定性分析作为兼容工具能力处理，不再占据通用 RunRequest 类型。
- 能力模式为 D2/D4，控制为 C2；本版继续是同步持久化，不新增 durable worker queue。

## Completed

- 已完成 AR-012 当前真实链路审计，确认请求合同、写作常量、skill、coverage、执行 schema 和测试均存在 MD 耦合。
- 已用反例证实 review 请求传入其他领域 topic 会被静默丢弃，非 MD idea 无可用领域 profile。
- 已从推送的 AR-012 提交 `68888a7` 创建 `codex/ar-013-contextual-domain-memory`。
- 严格 `ReviewRunRequest`、`ResearchContextMemory`、`context_only`、请求身份检查点和动态写作/coverage 已落地。
- 删除 `domain_profiles.py` 与核心 MD 语料；Orchestrator 由模型情境形成 research questions/variables，公共 execution 改为 `ResearchResultInput` 登记边界。
- 通用 scientific-review skill 2.0.0 与 standalone 0.2.0 已构建；wheel/ZIP 不含领域控制内容，clean venv 无 LangGraph。
- 真实 GLM 原主题长文和无关软件供应链情境 HTTP 均完成；第二领域使用 synthetic acceptance fixture，边界已写入证据。
- 根 52 tests、包 2 tests、Ruff、doctor、双 Project-to-Act validate、repo-task-sync、CRC、秘密和 diff 检查通过；strict 模式如实保留既有 schema v1/自定义二级标题告警，不把告警写成通过。

## Pending

- 无 AR-013 范围内待办。全文 locator、领域专家审核、认证/durable worker 仍属于后续 Gate。

## Next step

用户质检新候选稿；如进入生产部署，另立 durable worker/认证任务，不在本分支伪装完成。

## Verification

- [x] `py -3.12 -m ruff check src tests scripts packages/scientific-review-service`
- [x] `PYTHONPATH=src py -3.12 -m pytest -W error -q`（52 passed）
- [x] 独立包 pytest（2 passed）与 clean wheel install
- [x] 同一 API 的 MD + 非 MD 双领域离线旅程
- [x] 受管 GLM 原主题长文 + 非 MD HTTP context-only 旅程
- [x] 根与论文 Project-to-Act validate（`valid=true`；strict 模式仅有既有 schema v1/自定义二级标题告警）
- [x] `node .ai-team/check.mjs --base codex/ar-012-standalone-review-service`
- [x] `git diff --check`、wheel/ZIP CRC、领域控制内容与 tracked secret scan

## Handoff note

- From: `Codex`
- To: `Codex`
- Summary: AR-013 已完整移除由领域包控制通用写作/执行的耦合；领域知识成为请求与 corpus 形成的项目情境记忆，同一 API/wheel 可直接启动新主题。
