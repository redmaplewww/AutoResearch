# AutoResearch 参考架构与功能设计

> 文档性质：开源方案优秀设计整合基线
> 适用项目：AutoResearch
> 核验快照：2026-08-22
> 功能状态事实源：[`../.project-to-act/PROJECT_FEATURES.md`](../.project-to-act/PROJECT_FEATURES.md) 与 [`FUNCTION_MATRIX.md`](FUNCTION_MATRIX.md)
> 实施分配事实源：[`AutoResearch_任务拆解书.md`](AutoResearch_任务拆解书.md)

## 1. 文档目的

本文档把多个开源 Research Agent 的优秀设计整合为一套统一的 AutoResearch 目标架构和功能规划。它回答四个问题：

1. AutoResearch 应由哪些层、Agent、确定性服务和数据对象组成；
2. 从研究 idea 到本地可复核稿件，信息、证据、实验结果和人工决定如何流动；
3. 哪些开源设计应吸收、如何适配现有五 Agent 和证据门禁边界；
4. 当前 0.1.0 Foundation、后续目标能力、真实试点和生产化之间如何区分。

本文档是架构与功能参考，不替代实际功能账本，也不表示文中所有目标能力已经实现。任何“已实现”结论均以当前代码、测试和 `FUNCTION_MATRIX.md` 为准。

## 2. 来源范围与排除边界

### 2.1 主体吸收的完整科研方案

| 方案 | 主要吸收设计 | 在 AutoResearch 中的落点 |
|---|---|---|
| AutoResearchClaw | 显式科研阶段、阶段输入输出合同、回退、人工协作、质量与引用检查、领域执行 Profile | M01、M03、M05–M10、M13 |
| Open Deep Research | 父图/研究子图、动态并行检索、研究 brief、网页压缩、不同阶段模型配置、MCP 工具扩展 | M03、M05、M13–M15 |
| PaperQA2 | 科学文献索引、元数据连接器、全文解析、定位证据、引文 ID、撤稿和期刊质量信息 | M05、M06、M11、M14 |
| GPT Researcher | 多检索器、Web/本地/hybrid 来源、流式进度、报告导出、API/UI、模型和搜索配置 | M05、M09、M13–M15 |
| AI Scientist-v2 | 假设风险、实验阶段、基线/消融、图表与论文复核、多轮稿件生成 | M07–M10；只吸收设计，不直接复制受限许可代码 |
| Agent Laboratory | 阶段协作、checkpoint、逐阶段人类反馈、评审后返回实验、累计研究资产 | M03、M08–M10、M12–M13 |
| Tongyi DeepResearch / WebWeaver | 长程信息搜索、动态提纲、证据 Memory Bank、按章节定向召回、文件/视觉工具 | M05、M06、M09、M11、M13 |

### 2.2 只吸收通用执行基础设施的方案

| 方案 | 保留 | 排除 |
|---|---|---|
| Arbor | Idea Tree 表达研究分支；隔离 worktree；开发信号与 held-out 复验分离；运行恢复和经验摘要 | 自主无限搜索、单指标最优分支、超时自动继续、Coordinator/Executor 替换现有五 Agent |
| CORAL | public/private 数据隔离；detached workspace 独立评测；Attempt ledger；Rubric；恢复和运行诊断 | Agent 群体进化、排行榜驱动、自动迁移、heartbeat 获得控制权、自动合并最佳代码 |

这些执行设计用于保证普通科研工作的隔离、复验和审计，不构成“自动优化产品”。

### 2.3 明确排除的纯自动优化方案

AIDE 与 Karpathy autoresearch 不进入本产品功能规划。下列能力明确排除：

- 自动修改训练代码并无限循环运行；
- 只按一个标量指标 keep/discard；
- 自动寻找超参数、模型结构或竞赛最优解；
- 以排行榜代替科学证据审核；
- 自动回退、重置或合并代码分支；
- 无人工目标确认、证据审查和停止条件的“整夜自治优化”。

## 3. 设计原则

### 3.1 认知与授权分离

Agent 负责理解、规划、综合、写作和审核建议；确定性服务负责身份、状态转换、数据校验、证据有效性、门禁、审批、幂等和审计。LLM 的文本、自评置信度或工具选择不能替代 GateDecision。

### 3.2 恰好五个业务 Agent

系统只保留：

1. `orchestrator`；
2. `paper_search`；
3. `paper_reader`；
4. `writer`；
5. `reviewer`。

Supervisor、Planner、Fact Checker、Citation Verifier、Experiment Manager、Knowledge Curator 等概念均实现为五 Agent 的阶段职责或确定性服务，不新增隐藏业务 Agent。

### 3.3 Evidence first，fail closed

关键结论必须形成 `Claim -> Evidence` 关系。题录、摘要、全文定位、实验运行、人工批准和经验记录具有不同证据强度。证据不足、来源不独立、工作未闭环、审核打回或人工未批准时，系统必须停止或请求修订。

### 3.4 有界上下文而非聊天堆积

LangGraph state 和 Agent handoff 只保存稳定 ID、短摘要、约束和当前目标。全文、网页原文、运行日志、完整聊天和大文件存入受控 artifact store，按需检索。压缩摘要不能取代原始证据 locator。

### 3.5 产物契约驱动阶段完成

每个阶段都要声明输入、输出、Definition of Done、失败分类、重试边界、回退目标和允许的下一状态。不能仅凭“Agent 说完成了”推进工作流。

### 3.6 可恢复、可复验、不可静默改史

暂停、失败、补证据、稿件修订和重新执行都保留旧记录。修订使用新版本和 `SUPERSEDES` 关系；失效使用 `INVALIDATES`；普通证据阻断后创建新 run，不静默改写旧结论。

### 3.7 人类可控制，但不能用交互模式降低门禁

用户可以提问、编辑、补材料、暂停、恢复、否决和要求回退。任何交互模式都不能跳过 L3/L4 证据要求，也不能因超时自动批准。

### 3.8 版权、安全和科研诚信内建

系统只处理开放获取或用户有权提供的全文；不绕过付费墙和访问控制；不伪造论文、实验、指标、引用或人工身份；计划、估计、虚拟结果和真实执行结果必须显式区分。

## 4. 总体分层架构

```mermaid
flowchart TB
    U[用户 / 研究负责人] --> I[CLI / HTTP API / Web UI]
    I --> APP[AutoResearch Application Service]

    subgraph RUNTIME[工作流与认知层]
        G[LangGraph Parent Graph]
        O[Orchestrator]
        S[Paper Search]
        R[Paper Reader]
        W[Writer]
        V[Reviewer]
        G --> O
        G --> S
        G --> R
        G --> W
        G --> V
    end

    subgraph RESEARCH[研究服务层]
        SRCH[Search Connector Registry]
        PARSE[Document Acquisition & Parsing]
        SYN[Synthesis & Novelty Service]
        EXEC[Execution Service]
        WRITE[Writing & Citation Service]
    end

    subgraph GOVERNANCE[治理与一致性层]
        HAND[Handoff & Context Assembler]
        EVID[Claim / Evidence / Bundle]
        GATE[Deterministic Gate Engine]
        STATE[State Machine / Checkpoint]
        POLICY[Security / License / Cost Policy]
        AUDIT[Append-only Audit]
    end

    subgraph KNOWLEDGE[长期知识层]
        WIKI[Partitioned Wiki]
        GRAPH[Evidence-linked Graph]
        PROFILE[User Profile]
        EXP[Experience & Evolution Proposals]
    end

    subgraph DATA[数据与基础设施层]
        DB[Canonical Store]
        OBJ[Artifact / Object Store]
        IDX[FTS / Vector Index]
        QUEUE[Task Queue / Workers]
        OBS[Telemetry / Cost / Health]
    end

    APP --> G
    O & S & R & W & V --> HAND
    S --> SRCH
    R --> PARSE
    O & R & V --> SYN
    O --> EXEC
    W & V --> WRITE
    SRCH & PARSE & SYN & EXEC & WRITE --> EVID
    HAND --> STATE
    EVID --> GATE
    POLICY --> GATE
    GATE --> STATE
    EVID --> AUDIT
    STATE --> AUDIT
    EVID --> WIKI
    WIKI <--> GRAPH
    WIKI --> PROFILE
    WIKI --> EXP
    GOVERNANCE --> DB
    KNOWLEDGE --> DB
    PARSE & EXEC & WRITE --> OBJ
    WIKI --> IDX
    APP --> QUEUE
    APP --> OBS
```

架构的核心不是让五个 Agent 互相自由聊天，而是让它们围绕规范数据对象协作。所有向下写入和向上恢复都经过应用服务与治理层。

## 5. 五 Agent 职责

| Agent | 核心职责 | 允许使用的能力 | 必须输出 | 明确禁止 |
|---|---|---|---|---|
| Orchestrator | 澄清 idea、Research Charter、问题拆解、阶段规划、任务派发、回退重规划 | 读取项目事实和 Gate 结果；请求检索、执行和审核服务 | charter、ResearchBrief、SearchPlan、WorkPackage、HandoffEnvelope | 自批创新、结果或外发；直接修改证据和 Gate |
| Paper Search | 生成/修订检索式、执行多源检索、候选筛选建议和检索诊断 | Connector Registry、并行检索任务、去重/版本关系服务 | SearchPlan、QueryTrace、PaperRecord、SearchCoverageReport | 无结果时编造论文；把搜索摘要当全文证据 |
| Paper Reader | 全文结构解析后的理解、ReadingCard、问答、跨论文比较、冲突和创新候选 | 授权文档、定位片段、表格/图像/公式解析结果、证据检索 | ReadingCard、ClaimMap、ComparisonMatrix、InnovationCandidate、ReadingAnswer | 用摘要冒充全文结论；确认未经反向检索的 novelty |
| Writer | 动态提纲、按章节证据召回、草稿、修订、润色、格式与引用装配 | 已放行 claim、结果 artifact、引用索引、目标模板和审稿意见 | Outline、ManuscriptRevision、CitationIndex、GapList、ChangeSummary | 新增无证据数字；补造实验；删除不确定性；自行标记可发布 |
| Reviewer | 范围、方法、证据、创新、结果、引用、复现和文稿质量审核 | 待审 artifact、EvidenceBundle、验收标准和旧审核记录 | ReviewReport、findings、required changes、Gate 建议、rollback target | 修改证据后自批；把写作风格判断当事实审核；越权批准 |

同一 Agent 可在不同阶段复用，但每次调用必须有独立任务 ID、checkpoint namespace 和 HandoffEnvelope。并行检索 worker 是同一 Paper Search Agent 的隔离调用或确定性连接器任务，不算新增业务 Agent。

## 6. 确定性服务目录

### 6.1 Project Service

- 创建论文项目文件夹和项目级 `.project-to-act`；
- 保存 idea、目标、非目标、目标 venue、资源和许可边界；
- 防止路径穿越、已有项目覆盖和跨项目数据混用；
- 管理本地交付包，但不自动投稿。

### 6.2 Workflow and State Service

- 维护父图、五 Agent 子图、条件边和合法状态迁移；
- 保存 checkpoint、interrupt、恢复游标和 workflow/schema version；
- 区分 `BLOCKED`、`INTERRUPTED`、`FAILED`、`REJECTED` 和 `COMPLETED`；
- 对旧 checkpoint 提供迁移或兼容策略。

### 6.3 Handoff and Context Assembler

- 校验 sender、receiver、project、run、task 和 schema version；
- 只装配当前任务需要的 artifact/evidence ID 和 bounded summary；
- 按风险、来源、证据等级、时效和许可过滤上下文；
- 对过长任务返回拆分请求，不截断成可能失真的上下文。

### 6.4 Search Connector Registry

- 统一 OpenAlex、Crossref、Semantic Scholar、arXiv、PubMed、OpenReview、临床试验等来源；
- 支持网络、用户 seed、本地文档和 hybrid 模式；
- 并行执行独立 query，记录 query、连接器、时间、分页、过滤条件和失败诊断；
- 统一 DOI、标题、作者、年份、预印本/期刊版本关系和去重；
- 不将“连接器成功”误报为检索覆盖充分。

### 6.5 Document Acquisition and Parsing

- 检查访问许可、开放获取状态和用户授权；
- 解析 PDF、HTML、DOCX、TXT、表格、图像和可选视频/音频；
- 保存页码、章节、段落、表格、图号、公式和字符 offset locator；
- 识别扫描件和 OCR 质量，低质量材料不得升级为强证据；
- 保存原始文件 checksum、解析器版本和派生 artifact lineage。

### 6.6 Claim and Evidence Service

- 登记题录、全文摘录、实验、人工、知识和经验证据；
- 构建支持、反驳、限制和未解决 Claim 关系；
- 进行独立来源归并、版本替代、撤稿/更正和证据失效传播；
- 为 Gate 和 Writer 生成 EvidenceBundle；
- 保留原始定位和来源，不允许摘要覆盖原始证据。

### 6.7 Synthesis and Novelty Service

- 生成相关工作矩阵、方法/数据/指标/限制对比；
- 识别共识、冲突、证据空白和适用边界；
- 对创新候选执行最近邻、反向检索和已知方案检索；
- 要求每个候选声明必要工作量、关键风险、最小验证和反证条件；
- 只输出 hypothesis/candidate，不自动确认 novelty。

### 6.8 Execution Service

Execution Service 负责执行研究计划，不负责自动寻找最优模型或超参数。

- 将放行的 WorkPackage 固化为不可歧义的 RunManifest；
- 记录代码/分析脚本版本、数据 checksum、环境、依赖、随机种子、资源和预算；
- 在隔离 worktree、容器、远程受控执行器或人工执行入口中运行；
- 执行器只能访问 manifest 明确授权的数据、网络和密钥代理；
- 保存 stdout/stderr、退出码、指标、图表、模型、表格和失败日志；
- 使用独立 validation workspace 复验 artifact；
- 结果只有在 lineage、验收和证据 Gate 通过后才能进入正式稿件。

明确不提供：无限运行、自动 keep/discard、排行榜、自动合并最佳代码、自动扩大预算和超时自动继续。

### 6.9 Writing and Citation Service

- 把提纲作为版本化“活文档”，允许随新证据修订；
- Writer 按章节检索相关 EvidenceBundle，而不是一次加载全部来源；
- 关键事实、数字、方法和结果 claim 必须绑定 citation/evidence ID；
- 引用装配只允许选择真实存在的 PaperRecord 和 locator；
- 支持 Markdown、DOCX、LaTeX/PDF 等导出适配；
- 修订保留 parent revision、diff、审稿意见和未解决缺口；
- Citation Verify 检查引用存在性、支持关系、重复、撤稿和 URL/DOI 一致性。

### 6.10 Reviewer and Gate Service

Reviewer 提供认知审核，Gate Service 做最终确定性计算。审核维度包括：

- scope 和 Research Charter 一致性；
- 文献覆盖与来源许可；
- claim/evidence 绑定；
- 方法、实验、统计和结果 lineage；
- novelty 表述强度与反向检索；
- 引用准确性、图表一致性和稿件缺口；
- 复现包、成本、隐私和交付完整性。

### 6.11 Knowledge, Profile and Evolution Services

- 论文、证据、经验、知识、画像和项目事实分区存储；
- Wiki revision 和图边必须绑定来源和 evidence ID；
- 检索先做确定性过滤，再做词法/向量召回、图扩展、融合和 rerank；
- 用户推断偏好有置信度和有效期，不能充当人工批准；
- 经验需记录适用条件、反例、复现次数和等级；
- 自进化只产生 proposal、回归要求和回滚点，不能直接改代码、Gate 或工作流。

### 6.12 Policy, Audit and Observability

- 管理模型、连接器、执行器、网络、许可、成本和外发策略；
- 记录 run/node/tool/gate/evidence/handoff/artifact 事件；
- 采集耗时、token、外部 API、执行资源、失败分类和重试次数；
- 日志不得包含密钥、Authorization header、完整论文或敏感原文；
- 提供健康检查、队列状态、阻断诊断、备份水位和恢复验证。

## 7. 端到端工作流

### 7.1 父生命周期

父图继续使用当前兼容状态：

```text
INTAKE
  -> SCOPED
  -> LITERATURE_SEARCHED
  -> LITERATURE_READ
  -> INNOVATION_REVIEWED
  -> EXECUTION_PLANNED
  -> DRAFT_WRITTEN
  -> DRAFT_REVIEWED
  -> RELEASE_PENDING
  -> RELEASED
```

M08 执行、文献筛选和稿件修改使用阶段内部子状态，不在未提供 checkpoint 迁移前破坏父状态枚举。

### 7.2 Idea 与 Research Charter

1. 用户提交 idea、目标、非目标、目标读者/venue、资源、时间、隐私和全文许可边界；
2. Orchestrator 提出澄清问题并生成 ResearchBrief；
3. 用户可编辑目标和约束；
4. Research Charter 固化研究问题、成功标准、风险和停止条件；
5. L0/L1 Gate 允许进入文献规划。

### 7.3 文献检索与筛选

```text
ResearchBrief
→ SearchPlan
→ 并行 Query Tasks
→ 多源候选
→ 去重/版本关联/许可诊断
→ Screening Set
→ Coverage Report
```

检索停止条件同时考虑目标覆盖、来源多样性、时间范围、反向检索和预算。连接器失败、零结果和受限全文必须显式记录。

### 7.4 阅读与证据提取

```text
PaperRecord
→ 授权与完整性检查
→ 结构解析
→ 定位片段
→ ReadingCard / ClaimMap
→ EvidenceItem
→ 跨论文综合
```

阅读问答只装配相关片段和必要定义。找不到证据时返回 `unresolved=true`，不使用模型常识填补论文内容。

### 7.5 综合与创新候选

1. 构建相关工作、方法、数据、指标、限制和冲突矩阵；
2. 识别研究空白和可能解释；
3. 生成可证伪 InnovationCandidate；
4. 执行最近邻与反向检索；
5. Reviewer 检查证据、区别特征、价值和反证条件；
6. Gate 决定进入工作计划、退回检索/阅读或拒绝候选。

### 7.6 工作计划与执行

```mermaid
flowchart LR
    C[InnovationCandidate] --> WP[WorkPackage]
    WP --> PG{Planning Gate}
    PG -->|REVISE| C
    PG -->|PASS| RM[RunManifest]
    RM --> EX[Isolated Execution]
    EX --> AR[Artifacts & Raw Results]
    AR --> IV[Independent Validation]
    IV --> RG{Result Gate}
    RG -->|REVISE| WP
    RG -->|PASS| ER[Result EvidenceBundle]
```

工作包可包含代码实验、统计分析、数据整理、模拟、人工实验交接或混合任务。系统只执行明确批准的任务，不自行改变科学目标或扩大资源范围。

### 7.7 动态提纲与稿件生成

1. Writer 根据 Research Charter、放行 claim 和目标模板生成提纲；
2. 提纲随证据和结果更新，但每次修改都版本化；
3. 每写一节，Context Assembler 只召回本节相关证据和前后文；
4. 缺实验时保留明确占位符，不能生成虚构 Results；
5. Writing Service 检查 citation ID、证据支持关系和引用格式；
6. 输出独立 ManuscriptRevision 和 GapList。

### 7.8 审核、返工和本地交付

Reviewer 对稿件执行证据、方法、结果、创新、引用和复现审核。每条 finding 必须包含严重度、对象、原因、证据、要求修改、回退阶段和复验条件。

返工采用定向路由：

- 文献不足：回 `paper_search`；
- 全文理解或 locator 问题：回 `paper_reader`；
- 创新证据不足：回综合与反向检索；
- 结果不闭环：回 WorkPackage/Execution；
- 表达和结构问题：回 `writer`；
- 系统/许可/人工问题：进入阻断或 interrupt。

本地交付包含稿件、引用索引、证据清单、运行 manifest、结果 artifact、审核记录、已知缺口和许可证说明。外部发送仍进入 L4 Gate，不自动执行。

## 8. 人类协作设计

### 8.1 交互模式

| 模式 | 用途 | 自动化边界 |
|---|---|---|
| Offline deterministic | 无网络、无模型的测试和受控材料处理 | 只运行确定性路径 |
| Assisted | 模型协助检索式、阅读、综合和写作 | 不能覆盖任何 Gate |
| Gate-driven | 平时自动推进，在明确 checkpoint 暂停 | 所有高风险 Gate 等待人类 |
| Co-pilot workshop | Idea、文献筛选、实验设计或稿件共创 | 用户可编辑产物，修改后重新审核 |
| Review-only | 系统准备完整材料，人类只做阶段审核 | 未响应时保持暂停，不自动继续 |

### 8.2 用户动作

允许动作包括 `view`、`ask`、`edit`、`inject evidence`、`approve`、`reject`、`pause`、`resume`、`request revision` 和 `rollback request`。`skip` 只可用于策略明确允许的低风险可选步骤，不能跳过证据、结果、引用或外发 Gate。

### 8.3 持久审批请求

审批请求必须包含 gate ID、风险等级、待审对象、EvidenceBundle、Reviewer findings、影响、截止/成本信息和允许动作。请求持久化后可跨进程恢复；超时只产生提醒或保持阻断，不产生批准。

## 9. 核心数据对象

| 对象 | 作用 | 核心不变量 |
|---|---|---|
| ResearchState | 父图状态 | 保存 ID 和短诊断，不保存全文 |
| ResearchBrief / Charter | 研究目标与约束 | 用户可审阅；变更需版本化 |
| SearchPlan / QueryTrace | 检索计划和实际执行 | query、来源、过滤和失败可追溯 |
| PaperRecord | 论文题录和来源 | DOI/source ID/版本关系去重；题录不代表全文许可 |
| ReadingCard | 结构化阅读结论 | 每个重要结论带 locator/evidence ID |
| ClaimRecord | 待论证主张 | 状态、范围、支持/反驳证据和适用边界明确；Foundation 可先由 EvidenceItem.claim 承载 |
| EvidenceItem | 不可覆盖证据 | project、source、locator、checksum、grade、valid、supersedes |
| EvidenceBundle | Gate/写作消费的证据包 | 独立来源、冲突、时效、许可和闭环可计算 |
| InnovationCandidate | 可证伪创新候选 | 最近邻、区别点、风险、最小验证和反证条件 |
| WorkPackage | 研究工作计划 | 目标、依赖、产物、验收、风险和审批点明确 |
| RunManifest | 一次真实执行定义 | 输入、代码、环境、种子、资源、预算和执行器不可歧义 |
| ResultRecord | 运行结果摘要 | 指向原始 artifact；区分成功、失败、部分和未知 |
| ArtifactRef | 大产物稳定引用 | URI、kind、checksum、size、producer、lineage |
| ManuscriptRevision | 稿件版本 | parent、evidence、gap、diff、release_ready 分离 |
| ReviewReport | 独立审核 | findings、严重度、回退目标和复验条件完整 |
| GateDecision | 最终策略结果 | PASS/REVISE/INTERRUPT/DENY；LLM 不可覆盖 |
| ExperienceRecord | 可复用经验候选 | 适用条件、反例、复现和晋级状态明确 |
| EvolutionProposal | 自进化建议 | proposal-only，带风险、回归和回滚要求 |

## 10. 证据、引用和门禁

### 10.1 证据链

```text
Source / Artifact
→ checksum + locator + acquisition metadata
→ EvidenceItem
→ supports / refutes / limits Claim
→ EvidenceBundle
→ Reviewer audit
→ Deterministic GateDecision
→ lifecycle transition + audit event
```

### 10.2 证据质量维度

Gate 不只检查数量或模型置信度，还检查：

- 类型：human、paper、experiment、experience、knowledge、system；
- 强度：题录/摘要、全文定位、原始结果、独立复验、具名人工批准；
- 直接性：证据是否直接支持当前 claim；
- 独立性：重复摘要和同一来源派生物不能重复计分；
- 时效与状态：更正、撤稿、过期和失效传播；
- 完整性：工作包、运行和 artifact lineage 是否闭环；
- 冲突：反驳证据是否被纳入并处理；
- 许可和范围：来源能否用于当前项目和交付物。

### 10.3 风险等级

当前 Foundation 继续使用 L0–L4 和 E0–E3/H3。生产化可在兼容迁移后扩展论文、实验、人工和复现证据家族，但不能把计划中的细粒度等级写成当前已实现。

### 10.4 永久硬阻断

- 伪造论文、作者、DOI、数据、实验、指标、工具结果或人工批准；
- 用摘要冒充全文证据；
- 删除失败或冲突证据以获得 PASS；
- 未经授权抓取受限全文；
- 无真实结果时生成正式 Results；
- 未经具名人工确认对外发送、发布、删除或执行高成本任务。

## 11. 上下文、记忆与知识架构

### 11.1 四种时间尺度

| 时间尺度 | 内容 | 规范载体 |
|---|---|---|
| 单次调用 | 当前目标、输入、约束和短上下文 | HandoffEnvelope / ContextPack |
| 单次 run | lifecycle、checkpoint、阻断和事件 | ResearchState / checkpoint / audit |
| 单项目 | 论文、证据、工作包、稿件和决定 | canonical store / paper-project folder |
| 跨项目 | 经复验的经验、知识和用户偏好 | partitioned Wiki+Graph / profile / experience |

### 11.2 分区与召回

论文、经验、知识、画像、项目和证据不能混成一个无类型向量库。推荐召回顺序：

1. 项目已确认事实和人工决定；
2. 当前 claim 的有效证据；
3. 论文库；
4. 经审核经验；
5. 概念知识；
6. 受控外部检索。

召回管线采用 ACL/项目/许可/有效性过滤，再执行词法、向量、图扩展、RRF/rerank 和证据包重排。所有命中保留原分区、record ID 和 evidence ID。

### 11.3 动态提纲与 Memory Bank

WebWeaver 式 Memory Bank 在本系统中不是自由文本缓存，而是由 `source ID + summary + evidence IDs + locator + validity` 组成的受控索引。Writer 每写一节按提纲节点召回，不允许引用只存在于摘要但无法回到原始来源的内容。

### 11.4 经验与自进化

运行日志、Agent note 和用户修正先形成经验候选。只有经过复验、反例检查、Reviewer 和人工批准后才能晋级。所谓“自进化”只提交变更提案，不自动更新提示词、Agent 权限、Gate、模型路由或工作流。

## 12. 完整功能目录

| 功能域 | 核心功能 | 当前 Foundation | 目标补充 |
|---|---|---|---|
| 项目与 Idea | 建项目、Research Charter、问题拆解、非目标、资源边界 | 已有基础实现 | 多领域 charter 模板、可视化编辑和变更审计 |
| 文献策略 | SearchPlan、seed、引用追踪、反向检索、停止条件 | 三连接器基础实现 | arXiv/PubMed/OpenReview/临床试验、时间过滤、覆盖诊断 |
| 文献获取 | OA/许可诊断、用户授权文件、hybrid corpus | seed 和网络题录基础 | Unpaywall、版本图、下载队列、缓存和许可策略包 |
| 全文解析 | 章节、页码、表格、图像、公式、OCR | 基础文本/locator | 多解析器 Profile、多模态、质量分和结构化表图 |
| 阅读陪跑 | ReadingCard、ClaimMap、问答、跨论文比较 | 已有基础实现 | 章节 checkpoint、公式/图表问答、冲突综合 |
| 创新分析 | 缺口、最近邻、反向检索、候选、反证条件 | 已有候选基础 | 近邻矩阵、领域 novelty policy、重复反例集 |
| 研究计划 | WorkPackage、依赖、风险、验收和成本 | 已有基础对象 | 资源规划、模板 Profile、人工实验交接 |
| 研究执行 | RunManifest、隔离执行、artifact lineage、复验 | 完成状态证据门槛基础 | worktree/container/remote worker、独立 validation、结果 Gate |
| 数据与统计 | 数据版本、质量检查、统计计划、失败分析 | 未完整实现 | 数据卡、统计检查、置信区间、敏感性和消融支持 |
| 动态提纲 | 提纲版本、证据覆盖、章节依赖 | 基础稿件流程 | living outline、章节级 evidence retrieval 和 coverage map |
| 论文写作 | 草稿、结果占位、修改、润色、模板导出 | 已有基础实现 | LaTeX/DOCX、目标 venue 模板、图表和引用装配 |
| 审核闭环 | Reviewer、findings、定向打回、复验 | 已有 L3 打回 | Rubric 包、图表/VLM 辅助、citation/claim audit |
| 本地交付 | 稿件、证据、运行、审计和许可清单 | 项目文件夹基础 | 可复现 bundle、checksum manifest、交付预检 |
| 人类协作 | ask/edit/approve/reject/pause/resume | L4 interrupt/resume 基础 | Workshop UI、持久审批队列、差异审阅 |
| 证据与 Gate | EvidenceItem、Bundle、L0–L4、失效 | 已有基础实现 | 冲突传播、证据家族、策略版本和领域包 |
| Wiki+Graph | 分区页面、图关系、检索 | 词法+一跳图基础 | FTS/vector/RRF/rerank、Neo4j 可重建投影 |
| 画像与经验 | 显式/推断偏好、经验晋级 | 已有基础实现 | 自助修改/删除、跨项目复验、过期降级 |
| 自进化 | proposal、审核、人工应用标记 | proposal-only 已实现 | 沙箱回归、canary、人工应用和回滚编排 |
| API/CLI/UI | 项目、run、证据、阅读、写作、审核 | CLI/FastAPI 基础 | Web UI、流式事件、认证、队列和跨项目面板 |
| 安全与隐私 | 密钥、许可、ACL、外发/删除 Gate | 本地安全边界基础 | 多租户 ACL、RLS、审计签名、隐私生命周期 |
| 可观测与运维 | 健康、事件、成本、备份恢复 | doctor/本地手册基础 | OpenTelemetry、告警、队列诊断、恢复演练和 SIEM |

## 13. API 与界面规划

### 13.1 统一应用服务

CLI、HTTP 和 Web UI 必须调用同一 AutoResearchApplication，不能各自实现状态转换或 Gate。所有写请求支持 idempotency key；长任务返回 run/task ID，通过事件流读取进度。

### 13.2 用户界面信息架构

建议至少包含：

- 项目总览：目标、阶段、阻断、预算和最近决定；
- Research Charter 编辑器；
- 文献检索式、来源、筛选和许可面板；
- 阅读卡、原文 locator 和 Claim/Evidence Map；
- InnovationCandidate 对比和反证条件；
- WorkPackage、RunManifest、执行状态和结果 lineage；
- 动态提纲、章节证据覆盖和稿件 diff；
- Reviewer findings 和定向返工；
- Gate/审批中心；
- Wiki+Graph、经验和自进化提案；
- 审计、成本、健康和恢复面板。

### 13.3 流式事件

对外事件只暴露结构化状态和安全摘要，例如 `run.started`、`node.completed`、`search.partial_failure`、`evidence.created`、`gate.revise`、`human.required`、`artifact.verified`。不流式暴露隐藏提示、密钥、完整原文或内部推理。

## 14. 部署与数据拓扑

### 14.1 Foundation Profile

- 单机 Python 3.12；
- SQLite canonical store；
- SQLite LangGraph checkpointer；
- 本地 paper-project 文件夹；
- 默认离线，API 只绑定 loopback；
- 可选受管模型与受控网络检索。

### 14.2 Production Target Profile

```mermaid
flowchart LR
    API[API / UI] --> APP[Application Service]
    APP --> PG[(PostgreSQL + RLS)]
    APP --> Q[Task Queue]
    Q --> SW[Search/Parse Workers]
    Q --> EW[Execution Workers]
    Q --> WW[Writing/Export Workers]
    SW & EW & WW --> OBJ[(Object Store)]
    APP --> VEC[(pgvector / FTS)]
    APP --> NEO[(Rebuildable Graph Projection)]
    APP --> OTEL[OpenTelemetry]
    APP --> KMS[Secrets / KMS Proxy]
```

PostgreSQL 是项目、run、claim、evidence、Gate、Wiki revision、profile 和 outbox 的规范源；对象存储保存大文件；图数据库是可从规范记录重建的投影，不能成为唯一事实源。

### 14.3 隔离与执行器

- 文献 parser 与研究执行 worker 分离；
- 高风险执行器采用容器/用户隔离、只读基线和最小网络权限；
- grader/validator 使用独立环境和隐藏测试数据；
- Agent 无权访问其他项目、私有 grader 数据或宿主机凭证；
- 远程执行只接受签名/校验后的 RunManifest，并回传 checksum artifact。

## 15. 非功能要求

| 属性 | 目标要求 |
|---|---|
| 可审计 | 每个关键状态、证据、Gate、人工动作和产物版本可追溯 |
| 可复现 | 真实结果有 RunManifest、环境、数据/代码 checksum、种子和原始 artifact |
| 一致性 | 状态转换 allowlist；跨存储写入通过事务/outbox/幂等保护 |
| 可恢复 | checkpoint、任务重试、人工 interrupt、备份与恢复水位明确 |
| 上下文安全 | bounded context、按需召回、分区/ACL/许可过滤 |
| 科研诚信 | 关键 claim 100% 证据绑定；虚拟/计划/估计/真实结果显式区分 |
| 安全 | 密钥不落 artifact/log；执行器最小权限；高风险动作 fail closed |
| 成本 | 模型、搜索、解析、存储和执行资源按项目/run 可计量和限额 |
| 可观测 | run/node/tool/gate/evidence/handoff 全链路事件和失败分类 |
| 可扩展 | Connector、Parser、Executor、Exporter、Policy Profile 可插拔且版本化 |

## 16. M00–M17 映射

| 模块 | 本文档对应架构 | 主要来源设计 |
|---|---|---|
| M00 项目治理与发布 | 文档事实源、版本、交付边界 | 当前 AutoResearch |
| M01 合同与交接 | 阶段合同、Handoff、ContextPack、核心对象 | AutoResearchClaw、Open Deep Research |
| M02 证据与门禁 | Claim/Evidence/Bundle、引用、失效和 Gate | PaperQA2、当前 AutoResearch |
| M03 LangGraph 工作流 | 父图、五子图、并行调用、回退、checkpoint/HITL | Open Deep Research、AutoResearchClaw、Agent Laboratory |
| M04 规范存储与幂等 | canonical store、audit、artifact、outbox | 当前 AutoResearch、CORAL 受限设计 |
| M05 论文搜索 | Connector Registry、并行 query、去重和覆盖诊断 | PaperQA2、GPT Researcher、Tongyi |
| M06 论文读取 | 多解析器、locator、ReadingCard、陪读和 ClaimMap | PaperQA2、Tongyi/WebWeaver |
| M07 创新与相关工作 | 综合矩阵、最近邻、反向检索、反证条件 | AutoResearchClaw、AI Scientist-v2 |
| M08 工作执行与结果 | WorkPackage、RunManifest、隔离执行、复验和 lineage | AutoResearchClaw、AI Scientist-v2、Arbor/CORAL 受限设计 |
| M09 写作 | 动态提纲、章节召回、稿件版本和引用装配 | WebWeaver、AutoResearchClaw、GPT Researcher |
| M10 审核 | Reviewer、Rubric、定向打回、图表和引用检查 | AI Scientist-v2、Agent Laboratory、CORAL 受限设计 |
| M11 Wiki+Graph | 分区 Memory Bank、图关系和分级召回 | WebWeaver、PaperQA2、当前 AutoResearch |
| M12 画像、经验与自进化 | 累计研究资产、经验提案和人工晋级 | Agent Laboratory、Arbor 受限设计、当前 AutoResearch |
| M13 API、CLI 与界面 | 统一应用服务、流式事件、Workshop 和导出 | GPT Researcher、Open Deep Research、AutoResearchClaw |
| M14 安全、隐私与模型配置 | 许可、受管模型、执行隔离、ACL 和外发 Gate | PaperQA2、GPT Researcher 安全教训、当前 AutoResearch |
| M15 可观测、运维与灾备 | 事件、健康、成本、恢复、队列和备份 | GPT Researcher、CORAL 受限设计 |
| M16 真实论文试点 | gold query、人工 ReadingCard、真实执行和稿件审查 | 必须由真实项目验证，不能由仓库设计代替 |
| M17 生产化与规模验证 | Postgres/pgvector、队列、对象存储、RLS、并发和 DR | 综合目标拓扑 |

## 17. 实施顺序

### 阶段 A：稳定治理内核

完成 M01–M04 的 schema、阶段合同、Gate policy、checkpoint 兼容、canonical store、artifact 和幂等。任何外部能力都必须先通过这一层。

### 阶段 B：建立真实文献证据链

扩展 M05–M07 的连接器、全文许可、解析 Profile、locator、ClaimMap、综合和反向检索。使用真实领域 gold query 和人工阅读卡验收。

### 阶段 C：补齐非自动优化的执行闭环

优先实现 M08 的 RunManifest、隔离执行、独立 validation、artifact lineage 和 Result Gate。每次执行由明确 WorkPackage 触发，不运行自动寻优循环。

### 阶段 D：稿件和审核闭环

引入动态提纲、章节级证据召回、稿件 revision、citation verify、Reviewer Rubric 和定向返工。内部缺口稿与正式交付稿严格分开。

### 阶段 E：知识、界面和运维

完成分区检索、画像/经验、自进化 proposal、Web UI、审批中心、流式事件、认证、观测和恢复工具。

### 阶段 F：真实 Pilot 后生产化

先用一个真实 idea、授权 corpus、真实工作和人工审查完成 M16；再根据实际单机、内网团队或云端规模推进 M17。不能用 demo 或作者 benchmark 替代真实项目验收。

## 18. 验收基线

1. 业务 Agent registry 始终恰好五个；
2. 非法状态转换和 Gate 绕过率为零；
3. 关键事实、数字、方法和结果 claim 全部绑定有效 evidence ID；
4. 文献问答缺材料时返回 unresolved，不生成猜测；
5. 撤稿、更正和证据失效可阻止旧结论继续放行；
6. 每个真实结果都可追到 WorkPackage、RunManifest、代码/数据/环境和原始 artifact；
7. Writer 无法消费未放行结果，Reviewer 无法修改证据后自批；
8. checkpoint、interrupt 和进程恢复不重复不可逆动作；
9. 不同项目、知识分区和用户数据的隔离测试通过；
10. 外发、删除、覆盖和高成本执行没有具名人工批准时保持阻断；
11. 本地交付包包含稿件、引用、证据、运行、审核、缺口和许可证说明；
12. 一个真实论文试点保留完整 run/evidence/gate/handoff/artifact 记录。

## 19. 不直接照搬的设计

- AutoResearchClaw 的 skip、超时自动继续和 Agent 代批；
- Open Deep Research 将压缩 notes 直接当最终依据；
- PaperQA2 在超时后强制生成答案；
- GPT Researcher 的未认证演示后端和用户可控 MCP 命令执行；
- AI Scientist-v2 的受限许可代码、开放式成功率假设和无人工科研 Gate；
- Agent Laboratory 的额外角色 Agent、未完成并行实验室路径和 pickle 作为生产存储；
- Tongyi Heavy Mode 未完整开源部分、未公开训练数据和高资源参考部署假设；
- Arbor/CORAL 的自动进化、标量排行榜、自动迁移/合并和 heartbeat 控制语义；
- AIDE、Karpathy autoresearch 的纯自动优化循环。

## 20. 官方参考来源

- AutoResearchClaw：<https://github.com/aiming-lab/AutoResearchClaw>
- Open Deep Research：<https://github.com/langchain-ai/open_deep_research>
- PaperQA2：<https://github.com/Future-House/paper-qa>
- GPT Researcher：<https://github.com/assafelovic/gpt-researcher>
- AI Scientist-v2：<https://github.com/SakanaAI/AI-Scientist-v2>
- Agent Laboratory：<https://github.com/SamuelSchmidgall/AgentLaboratory>
- Tongyi DeepResearch / WebWeaver：<https://github.com/Alibaba-NLP/DeepResearch>
- Arbor（仅通用执行设计）：<https://github.com/RUC-NLPIR/Arbor>
- CORAL（仅通用执行设计）：<https://github.com/Human-Agent-Society/CORAL>

许可证提示：顶层仓库许可证不自动覆盖模型权重、数据集、内嵌外部 Agent、解析器和商业 API。AI Scientist-v2 使用自定义许可证；所有代码级复用必须再次检查具体文件、依赖和模型卡。本文档目前只吸收设计思想，不引入上述仓库源码。
