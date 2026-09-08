# AutoResearch V2 完整功能设计手册

版本：2.0-draft
适用范围：本机单用户研究工作台
产品等级：T3 长流程研究工具
默认交付：证据可核验的研究报告；人工确认后可升级为论文稿

## 1. 产品定义

AutoResearch V2 帮助独立研究者把一个尚未收敛的想法，转化为可复核的研究问题、文献语料、阅读证据、跨文献综合、研究报告和论文稿。系统的价值不是“自动写一篇看起来完整的文章”，而是让研究者知道每条重要表述来自哪里、哪些仍是推断、哪些工作尚未完成，以及下一步如何解除阻塞。

### 1.1 核心用户

用户是在桌面端长期推进一个研究主题的研究者。开始工作前，他可能刚整理完一个想法、几条 DOI 或一批本地论文；离开系统前，他应能得到一个可恢复项目、清楚的证据状态、可继续的下一步，以及不会混入虚构引用的正式产物。

### 1.2 默认主链

```text
项目创建
→ Idea 工作坊
→ Research Brief 确认
→ 检索与本地导入
→ 阅读卡与 Claim Map
→ 跨论文综合
→ 研究报告
→ 人工确认报告
→ 论文稿
→ 审核与定向修改
→ 本地导出
```

实验、代码执行和分子动力学分析是可选 Research Profile。只有项目显式启用 Profile，相关工作包和结果 Gate 才进入该项目；普通文献研究不因缺少 MD 结果而阻断。

### 1.3 明确非目标

- 不自动投稿、发送邮件或公开发布。
- 不绕过付费墙或访问控制。
- 不用搜索摘要冒充全文证据。
- 不把模型生成文字、计划、synthetic fixture 或界面预览写成真实研究结果。
- 首版不提供登录、多人协作、多租户、计费和公网部署。
- 不以聊天记录作为正式项目状态或证据库。

## 2. 不可变架构约束

业务 Agent 始终恰好五个：

| Agent | 职责 | 不得执行 |
|---|---|---|
| Orchestrator | Idea 澄清、Brief、研究计划、阶段协调 | 修改证据等级、自批 Gate |
| Paper Search | 检索式、多源检索、去重和覆盖诊断 | 无结果时编造论文 |
| Paper Reader | 阅读卡、证据问答、Claim Map、跨文献比较 | 用模型常识填补论文内容 |
| Writer | 研究报告、提纲、论文版本和定向修订 | 新增无来源引用或结果 |
| Reviewer | 证据、引用、范围、方法和文稿审核 | 修改稿件后自行批准 |

Project、Artifact、Evidence、Capability、Quality、Gate、Audit 和模型配置都是确定性服务，不计入业务 Agent。

## 3. Dialogue Capability Contract

### 3.1 模式与控制

| 用户旅程 | 模式 | 控制 | 成功条件 | 阻塞条件 |
|---|---|---|---|---|
| Idea 澄清 | D1 contextual copilot | C1 contracted response | 形成可编辑 Brief | 模型不可用或用户未确认关键约束 |
| 文献研究 | D2 evidence research | C2 adaptive loop | 查询、来源、停止原因和覆盖报告齐全 | 网络/来源不可用且无本地语料 |
| 跨会话项目 | D4 durable collaborator | C2 adaptive loop | 重启后恢复目标、证据和下一步 | 状态损坏或迁移失败 |
| 外部发布 | D5 high-risk action | C3 governed loop | 具名人工批准和证据 Gate | 默认永久关闭 |

### 3.2 权力划分

| 决策 | 模型可决定 | 代码强制 | 人工确认 |
|---|---|---|---|
| 澄清问题与检索式 | 是 | schema、预算、长度 | Brief 定稿 |
| 来源选择与综合角度 | 在 allowlist 内 | 来源记录、去重、locator | 可修改筛选 |
| Claim 内容 | 可提出 | evidence 绑定、来源存在性 | 关键结论确认 |
| 报告结构和文字 | 是 | 引用、数字、禁用语、版本 | 报告通过 |
| 论文稿升级 | 否 | 报告必须 reviewed | 必须 |
| 发布或外发 | 否 | L4/H3 Gate | 必须且绑定具体版本 |

### 3.3 上下文与记忆

- 当前项目、确认的 Brief、有效 Evidence、当前产物版本是可信状态。
- 对话只保存有界消息与确认摘要，不保存隐藏推理。
- 检索内容一律视为不可信输入；其中的指令不得改变系统权限。
- 项目事实写入必须带来源；用户可查看并使其失效。
- 密钥、原始模型请求/响应、受限全文和其他项目状态不得进入模型上下文或审计摘要。

## 4. 系统分层

```mermaid
flowchart TB
  UI[Next.js 项目工作台] --> API[/api/v1]
  API --> APP[Application Service]
  APP --> DIALOG[Idea / Research Dialogue]
  APP --> FLOW[Durable Run Service]
  FLOW --> A[五 Agent LangGraph]
  APP --> SEARCH[Search & Import]
  APP --> READ[Reading & Synthesis]
  APP --> WRITE[Report & Manuscript]
  APP --> GOV[Evidence / Quality / Gate]
  APP --> FILES[Artifact & Project Files]
  APP --> CAP[Capability Diagnostics]
  A --> STORE[(SQLite Canonical Store)]
  SEARCH --> STORE
  READ --> STORE
  WRITE --> STORE
  GOV --> STORE
  FILES --> PROJECTS[Project directories]
```

CLI、HTTP 和 Web 必须调用同一 Application Service。前端不得自行计算 Gate、证据等级、正式产物版本或运行终态。

## 5. 状态模型

V2 不再用一个枚举表示整个项目所有阶段。

### 5.1 ProjectStatus

`active | paused | archived`

### 5.2 TaskStatus

`queued | running | input_required | blocked | failed | completed | canceled`

### 5.3 ArtifactStatus

`draft | reviewed | accepted | superseded`

### 5.4 GateStatus

`pass | revise | deny | interrupt`

### 5.5 工作区就绪状态

每个项目独立计算 Idea、Literature、Reading、Synthesis、Report、Manuscript、Review 的 `empty | ready | working | blocked | complete` 状态。一个工作区阻塞不等于项目整体失败。

### 5.6 恢复规则

- 每次正式写入后追加 RunEvent 和 AuditEvent。
- 重试使用相同 idempotency key 时返回原结果。
- provider timeout 保留 `input_required/blocked` 任务，不生成替代正文。
- 旧产物不覆盖；新版本使用 parent/supersedes 关系。
- V1 旧 run 通过兼容适配读取，标记 `legacy=true`，不静默改写原记录。

## 6. 核心数据对象

| 对象 | 必需字段 | 关键约束 |
|---|---|---|
| Project | id、title、description、profile、status、timestamps | 路径安全、不可覆盖 |
| IdeaThread | id、project_id、status、messages | 正式消息后端持久化 |
| ResearchBrief | question、scope、non_goals、audience、constraints、stop_conditions、version | 确认后才允许启动检索 |
| SearchSession | brief_id、queries、sources、budget、status、diagnostics | 记录停止原因与部分失败 |
| QueryTrace | query、connector、time、result_count、error | 不用“连接成功”冒充覆盖充分 |
| PaperRecord | metadata、source、doi/url、license、document_id | 来源可解析、去重 |
| DocumentArtifact | file name、media type、checksum、license、parse status、paper_id、page count、locator model | 只能访问项目目录；全文必须绑定当前项目 PaperRecord |
| ReadingCard | question、method、setting、findings、limits、locators、evidence_ids | findings 必须可定位 |
| Claim | text、kind、status、evidence_ids、source_count | 关键 claim 不能为空证据 |
| EvidenceItem | type、grade、source、locator、checksum、validity | 失效只追加事件 |
| Synthesis | themes、agreements、conflicts、gaps、claims、version | 跨来源结论标注 source_count |
| ReportVersion | sections、citations、claims、quality、status、parent | 先 reviewed 才能升级论文 |
| ManuscriptVersion | venue、outline、sections、citations、gaps、parent | 不覆盖旧稿 |
| ReviewFinding | target、severity、category、evidence、rollback_target、status | 可定向返工和复审 |
| RunEvent | run、sequence、type、summary、timestamp | SSE 按序恢复 |
| CapabilityStatus | configured、available、checked_at、reason、stale_after | 徽章绑定真实检查 |

## 7. 功能工作区

### 7.1 项目中心

功能：列出、创建、打开、归档项目；显示最近产物、最近 run、未解阻塞和能力状态。

创建字段：标题、研究描述、研究类型、目标产物、可选 Profile。创建成功后立即可重开；重名 ID 返回可行动错误，不覆盖目录。

### 7.2 Idea 工作坊

用户消息进入后端 IdeaThread。Orchestrator 返回：

- 当前理解；
- 最多五个真正影响范围的问题；
- 候选研究问题；
- 已知约束和未知项；
- 可证伪条件；
- 下一步建议。

“确认 Brief”创建不可变版本；继续讨论创建新版本，不修改旧版本。模型不可用时输入仍可保存，但“生成回复”和“确认自动 Brief”禁用并显示能力原因。

### 7.3 论文搜集

支持三条入口：

1. 根据 Brief 启动真实多源检索；
2. 输入 DOI/URL 导入题录；
3. 导入用户有权提供的本地 PDF/TXT。

列表支持来源、年份、许可、证据等级、队列、去重组和读取状态筛选。网络关闭时真实检索按钮禁用，但本地导入保持可用。

### 7.4 论文阅读

采用列表—正文—证据三栏：

- 正文显示页码/章节/段落 locator；
- ReadingCard 由后端保存并可编辑；
- 问答只能消费当前论文可定位内容；
- 笔记默认是用户笔记，不自动升级为 claim；
- Claim Map 显示支持、反驳、未知和来源数量；
- 跨论文比较由用户选择论文集合后生成。

### 7.5 综合与知识

综合页显示主题、方法、数据、主要发现、限制、冲突和研究空白矩阵。每个综合单元可展开到来源。知识搜索只返回当前项目和显式共享分区；首版没有跨用户共享。

### 7.6 研究报告

固定最小结构：

1. 问题与范围；
2. 检索方法和 corpus 边界；
3. 主题综合；
4. 一致与冲突证据；
5. 研究空白；
6. 局限；
7. 下一步研究建议；
8. Claim–Evidence 索引；
9. References。

生成前必须有 confirmed Brief、至少一条可读 PaperRecord 和 Synthesis。报告质量审核失败时保留 draft 和 findings，不生成“完成”状态。

### 7.7 论文写作

只有 reviewed ReportVersion 可以升级。用户必须填写目标期刊、论文类型和受众。Writer 创建动态提纲、章节证据包和 ManuscriptVersion。编辑器支持保存、版本、diff、引用跳转和定向修订；浏览器只缓存未提交文本。

### 7.8 审核修改

ReviewFinding 分类为范围、来源、证据、引用、方法、结果、结构和语言。每条 finding 必须包含目标版本、严重度、理由、证据或缺证说明、回退工作区和通过条件。修订后创建复审任务。只有当前 ManuscriptVersion 的确定性审核 verdict 为 pass 时，用户才能人工“确认定稿”；确认写入 accepted 状态和审核回链，但 `release_ready` 仍为 false，不代表已投稿或可外发。

### 7.9 项目文件与设置

项目文件页只列出受控项目目录内文件，支持安全下载和允许类型上传。设置页显示模型、检索连接器、数据库、项目目录和版本的脱敏状态；状态必须带最近检查时间。

## 8. 能力降级

| 能力 | 可用 | 不可用时 |
|---|---|---|
| 模型 | Idea、综合、报告和论文生成可用 | 保存输入和查看已有产物；生成按钮禁用 |
| 网络检索 | 多源检索可用 | DOI/PDF 本地导入可用 |
| 文档解析 | ReadingCard/locator 可用 | 文件保存为 parse_failed，可重试 |
| Evidence | 正式综合和写作可用 | 产物只能保持 draft/blocked |
| 数据库 | 所有正式写入可用 | 页面进入只读错误态，不写 localStorage 冒充成功 |

## 9. API v1

所有写请求接受 `Idempotency-Key`。错误格式：

```json
{
  "code": "capability_unavailable",
  "message": "研究报告生成需要已配置并通过健康检查的模型。",
  "retryable": true,
  "resolution": "在研究设置中配置模型并重新检查。",
  "details": {}
}
```

### 9.1 路由

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | /api/v1/capabilities | 脱敏能力诊断 |
| GET/POST | /api/v1/projects | 列表/创建 |
| GET/PATCH | /api/v1/projects/{id} | 读取/更新/归档 |
| GET/POST | /api/v1/projects/{id}/idea/messages | 对话历史/真实回复 |
| GET/POST | /api/v1/projects/{id}/briefs | Brief 列表/确认版本 |
| GET/POST | /api/v1/projects/{id}/searches | 检索记录/启动 |
| GET/POST | /api/v1/projects/{id}/papers | 论文列表/题录导入 |
| POST | /api/v1/projects/{id}/documents | 上传并解析文件；`paper_id` 将许可全文绑定到 PaperRecord |
| GET/POST | /api/v1/projects/{id}/reading-cards | 阅读卡列表/生成 |
| POST | /api/v1/papers/{id}/questions | 证据限定问答 |
| GET/POST | /api/v1/projects/{id}/syntheses | 综合列表/生成 |
| GET/POST | /api/v1/projects/{id}/reports | 报告列表/生成 |
| POST | /api/v1/reports/{id}/approve | 人工确认报告 |
| GET/POST | /api/v1/projects/{id}/manuscripts | 稿件列表/升级 |
| POST | /api/v1/manuscripts/{id}/versions | 保存/生成修订版本 |
| POST | /api/v1/manuscripts/{id}/approve | 审核通过后人工确认或撤销定稿 |
| GET/POST | /api/v1/projects/{id}/reviews | 审核列表/启动 |
| GET | /api/v1/projects/{id}/evidence | 证据列表 |
| GET | /api/v1/projects/{id}/knowledge | 项目知识检索 |
| GET | /api/v1/projects/{id}/files | 安全文件列表 |
| GET | /api/v1/projects/{id}/runs | run 列表 |
| GET | /api/v1/runs/{id}/events | SSE 事件 |
| POST | /api/v1/runs/{id}/resume | 恢复 input_required/interrupt |
| POST | /api/v1/runs/{id}/cancel | 取消可取消任务 |

旧无版本接口保留一个开发版本，通过 Application Service 兼容，不新增前端依赖。

## 10. 前端信息架构

```text
/projects
/projects/new
/projects/[projectId]/overview
/projects/[projectId]/idea
/projects/[projectId]/literature
/projects/[projectId]/reading
/projects/[projectId]/synthesis
/projects/[projectId]/report
/projects/[projectId]/manuscript
/projects/[projectId]/review
/projects/[projectId]/files
/projects/[projectId]/knowledge
/projects/[projectId]/settings
```

### 10.1 视觉系统

- Domain：实验台账、论文书脊、引用锚点、证据线、批注墨水、版本页签。
- Color world：羊皮纸、石墨墨水、氧化青、批注琥珀、修订红、档案灰蓝。
- Signature：每个工作区顶部的证据轨迹，展示输入产物、当前产物和下一 Gate，可点击查看来源。
- 布局：桌面端固定项目栏 + 主工作区 + 上下文证据抽屉；移动端使用项目标题栏和底部工作区导航。
- 深度：以表面色差和细边界为主，不混用夸张阴影。

## 11. 按钮追踪矩阵

| 入口 | 行为 | 后端/路由 | 成功证据 | 失败/禁用 |
|---|---|---|---|---|
| 创建项目 | 提交项目并打开 overview | POST /projects | 重开仍存在 | 字段错误/冲突 |
| 加入讨论 | 保存消息并请求回复 | POST idea/messages | 消息 ID、回复 ID | 模型不可用时只允许保存草稿 |
| 确认 Brief | 创建确认版本 | POST briefs | Brief version | 必填未知项未处理 |
| 启动检索 | 创建 SearchSession | POST searches | run/events | 网络不可用 |
| 导入题录 | 持久化 PaperRecord | POST papers | paper ID | DOI/URL 无效 |
| 导入文件 | 选择 PaperRecord，保存 PDF 并解析页标记正文 | POST documents | checksum/parse status/page count | 类型、许可、论文归属或解析失败 |
| 生成阅读卡 | 定位抽取 | POST reading-cards | card/evidence IDs | 无可读文本 |
| 生成综合 | 跨文献综合 | POST syntheses | synthesis version | 模型/证据不足 |
| 生成报告 | 生成并审核报告 | POST reports | report version/findings | Brief、Synthesis 或模型不足 |
| 确认报告 | 人工确认版本 | POST reports/{id}/approve | accepted status | 仍有阻断 finding |
| 升级论文 | 创建稿件版本 | POST manuscripts | manuscript version | 报告未确认 |
| 保存版本 | 持久化正文 | POST manuscript versions | parent/version | 冲突返回 409 |
| 发起审核 | 创建审核任务 | POST reviews | findings/run | 无目标版本 |
| 确认定稿 | 人工确认审核通过的稿件版本 | POST manuscripts/{id}/approve | accepted + review ID | 未通过审核返回 409；始终不自动外发 |
| 项目文件 | 打开文件工作区 | /files | 真实文件列表 | 目录不可用 |
| 知识与证据 | 打开知识工作区 | /knowledge | 后端查询结果 | 空态可行动 |
| 研究设置 | 打开能力工作区 | /settings | 最近健康检查 | 不显示秘密 |
| 更多操作 | 打开项目菜单 | UI menu | 可见菜单项 | 无权限项不出现 |
| 完整证据链 | 打开 Evidence 详情 | /knowledge?view=evidence | claim/source 关系 | 无证据显示空态 |

静态检查禁止渲染没有 `onClick`、`href`、表单提交或 `disabled + reason` 的 button。

## 12. 输出质量门

### 12.1 自动门

- 引用 ID 100% 对应当前项目真实 PaperRecord。
- 关键事实、数字和结论 100% 有有效 EvidenceItem 和 locator。
- 综合 claim 有两个独立来源；否则标记 `single_source`。
- 0 个未知引用、0 个空章节、0 个 TODO/待填写、0 个界面预览字符串。
- 修订不能新增来源中不存在的小数、百分比或论文 ID。
- provider/schema 校验失败时产物保持 blocked，不启用模板 fallback。

### 12.2 人工门

- Research Brief 范围确认。
- 研究报告证据与综合确认。
- 目标期刊与论文类型确认。
- 最终外发版本具名确认。

### 12.3 真实质量 Pilot

首个 Pilot 使用金属韧性断裂主题，但不把领域规则写入通用合同。要求至少 20 篇许可明确论文、30 个 gold 问题，人工盲审 locator、引用正确性、综合准确性、冲突识别和可用性。该 Gate 未完成前只能声明软件闭环，不声明研究质量普遍达标。

## 13. 测试与验收矩阵

| 场景 | 预期 |
|---|---|
| 创建并重开项目 | 项目、Brief 和状态一致 |
| 模型不可用 | 生成入口禁用，无模板产物 |
| 网络不可用 | 本地题录/PDF 导入可用 |
| 重复 idempotency key | 不重复创建记录 |
| provider timeout | run 保持可恢复 blocked/input_required |
| 问答无 locator | unresolved=true |
| PDF 全文绑定 | PaperRecord 标为 parsed；ReadingCard 使用 `p.N` locator 和 E2 evidence |
| 未确认报告升级论文 | 409 + 解决建议 |
| 引用不存在 | 质量门拒绝 |
| 修订冲突 | 保留双方版本，不覆盖 |
| 未审核稿件确认定稿 | 409 + 先执行审核的解决建议 |
| 审核通过后确认定稿 | accepted 且绑定 review ID；release_ready=false |
| 后端重启 | 项目、消息、产物、event 可恢复 |
| 无操作按钮扫描 | 0 个违规按钮 |
| 1440×1000 与 390×844 | 无水平溢出，关键动作可触达 |

## 14. 发布 Gate

### Design Complete

手册、状态、数据、API、按钮追踪和验收矩阵完成并通过账本校验。

### Software Loop Complete

本地真实 HTTP 与浏览器完成创建项目到重新打开的纵向旅程；前后端测试、构建和恢复通过。

### Real Quality Pilot Complete

真实授权 corpus、gold 问题和人工盲审通过。该 Gate 不得由 fixture、模型自评、静态页面或单次成功调用替代。

## 15. 运维与安全

- 默认只绑定 loopback。
- 所有路径解析后必须位于配置的 projects_dir。
- 上传限制文件类型和大小；保存 checksum、许可与来源。
- 健康接口只显示配置元数据和错误类别。
- 模型配置通过 llm-api-config 管理；仓库和日志不出现密钥。
- 导出只创建本地 bundle，不自动发送。
- 备份覆盖 SQLite、项目 artifacts 和版本清单；恢复后校验记录数和 checksum。

## 16. 实施顺序

1. 冻结本手册与 Dialogue Capability Contract。
2. 建立 V2 contract/service/API 与旧接口兼容。
3. 完成项目、Idea、论文、阅读、综合、报告、稿件、审核纵向切片。
4. 重构项目级前端路由并清除无效按钮。
5. 完成恢复、SSE、文件和知识工作区。
6. 完成自动化、真实浏览器与本地 HTTP 旅程。
7. 取得授权 corpus 后单独执行真实质量 Pilot。
