# Current Task

- ID: `AR-014`
- Title: `Run three-domain short-review acceptance with managed GLM`
- Status: `done`
- Owner: `Codex`
- Next owner: `Codex`

## Goal

使用同一 scientific-review Agent、同一 HTTP/API 合同和同一受管 `glm-5.2` 配置，在三个相互独立领域分别生成一篇简短中文综述，验证新增领域无需安装、选择或修改领域包即可直接开始工作。

## Acceptance scenarios

- [x] 材料科学、软件工程、生物医学三个领域均从真实公开论文题录与公开摘要构建来源语料。
- [x] 三个请求均使用相同 `ReviewRunRequest` 和 `generate_only` 工作流，不传递领域包或领域选择参数。
- [x] 三次情境记忆、规划、草稿、全稿修订和确定性门禁均完成，正文来自受管 GLM 而非 Codex 手写。
- [x] 每篇短综述正文达到通用 grounding 最低门槛，同时遵从用户的短篇长度约束。
- [x] 输出保留 corpus、context、manuscript、receipt 和汇总证据；不保存密钥、鉴权头、原始 prompt 或原始 response。
- [x] 根测试、独立包测试、Ruff、doctor、Project-to-Act validate、repo-task-sync、秘密与 diff 检查通过。

## Invariants

- 三个领域只存在于验收用例和各自项目情境记忆中，不进入核心领域注册表、关键词路由或工具权限控制。
- 科学正文由受管 LLM 生成；模型只能使用当前 corpus 中公开摘要支持事实和数字。
- 公开摘要级验收不冒充全文系统综述、临床结论、专家审核或出版就绪。
- 保持恰好五个业务 Agent；本任务不增加隐藏 Agent。
- 不读取、打印、提交 `.env.local` 或任何 API 密钥。

## Decisions

- 测试领域为：分子动力学中的金属韧性断裂、软件供应链中的可复现构建证据、肠道微生物组与免疫检查点治疗响应。
- 文献语料优先从 OpenAlex 获取真实 DOI、题录和公开摘要；已有材料领域真实 corpus 可复用并复制到验收项目。
- 三个短综述作为隔离的验收项目保存在 `evidence/AR014_THREE_DOMAIN_REVIEWS/`，测试脚本中的领域列表不是产品运行时配置。
- 写作长度由请求的 `writing_constraints` 控制；核心不再用固定“至少 5000 字符”覆盖用户的短篇要求，但确定性 grounding 最低门槛保持不变。
- 情境记忆的精确术语覆盖率是诊断信号，不是稿件通过 Gate；事实 grounding 仍 fail-closed。

## Completed

- 已确认 AR-013 分支干净且与远端一致；GLM 受管配置元数据完整，未读取凭据。
- 已审计当前生成提示，发现固定“至少 5000 content characters”会与短综述请求冲突。
- 已完成三篇真实 GLM 短综述：材料 3,366、软件 3,809、生物医学 4,250 个非空白字符；每篇 8 个真实公开摘要来源。
- 已修复术语嵌套包装、千位数字等价、裸来源 ID 数字误报和 corpus 变化后的 checkpoint 身份冲突。
- 三篇分别包含 48、35、42 次引用；未知来源、语料外数字、占位符和过程泄漏均为 0。
- 已将 context 精确术语覆盖从硬 Gate 改为诊断，避免工作记忆重新控制写作流程。
- 已重新构建并干净安装 standalone 0.2.0；wheel SHA-256 为 `90572317...119b3`，ZIP 为 `5d4c550f...b3a3`。
- 根 56 tests、独立包 2 tests、Ruff、doctor、双 Project-to-Act validate 与 repo-task-sync 通过。

## Pending

- 无 AR-014 范围内待办。全文系统性召回、领域专家审核和出版级判断仍是后续 Gate。

## Next step

用户质检三篇短综述；如需提高某一领域的学术质量，再以该领域授权全文建立独立 gold set，而不是新增领域包。

## Verification

- [x] `py -3.12 -m ruff check src tests scripts packages/scientific-review-service`
- [x] `PYTHONPATH=src py -3.12 -m pytest -W error -q`（56 passed）
- [x] 独立包 pytest（2 passed）与 clean wheel install
- [x] 三领域真实受管 GLM `generate_only` 旅程
- [x] 根与既有论文项目 Project-to-Act validate
- [x] `node .ai-team/check.mjs --base codex/ar-013-contextual-domain-memory`
- [x] `git diff --check`、tracked secret scan

## Handoff note

- From: `Codex`
- To: `Codex`
- Summary: AR-014 已用同一 API/Writer/GLM 完成材料、软件、生物医学三篇真实公开摘要级短综述，并把 context 精确术语覆盖降为诊断而非控制 Gate。
