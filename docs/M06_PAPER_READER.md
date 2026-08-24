# M06 论文读取 Agent

## 交付范围

M06 已接入主 Research LangGraph 的 `paper_reader` 节点，保持业务 Agent 总数为五个。
首个切片支持调用方显式提供并声明有权处理的本地 born-digital PDF、UTF-8 TXT 和 Markdown；扫描件只返回
`ocr_required`，不在本任务中自动 OCR。摘要降级会明确标为 `source_scope=abstract` 和 E1，
不会冒充 E2 全文证据。

读取链路为：

    PaperRecord
      -> ParsedDocument + content-addressed DocumentBlock
      -> validated SourceLocator + EvidenceItem
      -> ReadingClaim / ClaimEvidenceBinding
      -> backward-compatible ReadingCard
      -> Reviewer handoff

PDF locator 包含文档 checksum、block ID、block ordinal、页码、可识别的章节/表/图标签和 quote 的
字符偏移。TXT/MD
没有伪造页码，使用稳定 block locator。缓存命中时会重新校验 block 文本 checksum 和归属；
缓存缺 block 或 checksum 不一致时，缓存会被判为无效，并从仍可读取的原始文件重建。只有重建
和 locator 再校验成功后才生成证据；原始文件也不可用时才返回结构化失败。

## 标准 ReadingCard

ReadingCard 保留旧字段供 Writer/Reviewer 兼容使用，同时增加十项有类型字段：

1. 从 PaperRecord 规范化的引用快照、显式版本、M05 OA/license 快照和全文 SHA-256；
2. 研究问题与作者主张；
3. 方法、数据集、基线、变量和评价指标；
4. 关键结果及页码、章节、表/图、block 和字符偏移；
5. 适用范围、假设、局限和失败案例；
6. 可复现资源与未定位到的资源；
7. 与当前 idea 的支持、冲突、正交、不可比或 unknown 关系；模型分类初始只标为 hypothesis；
8. 作者声称的创新与 Reader 推断的 hypothesis 分栏；
9. 未解决问题、待补读引用及逐项置信度；
10. 初始 `pending` 审核状态及待审核 evidence ID。

正文事实字段使用 ReadingClaim，不复制成无法回查的自由文本；每个 supported claim 都带逐字 quote、
evidence ID 和 SourceLocator。缺失项使用带 `kind` 的 ReadingGap 显式记录，表示“本次未定位到”，
不推断论文一定没有；`standard_v1` 要求每个核心栏目满足“有值或有对应 typed gap”。M05 的
`paper_open_access` 只读装配为访问快照；合法入口 URL 不会触发下载，也不会冒充本地全文。

## 模型与确定性边界

离线模式使用保守的确定性抽取。配置 LLM 时，最多抽取 24 个有界 block 作为认知输入，
模型只能返回已给出的 block ID、逐字 quote，以及 quote 内的原文 claim；任何不存在的
block、quote 或释义型 claim 都被拒绝并记录 diagnostic。模型不能生成 locator、checksum、
EvidenceGrade、ClaimStatus 或状态迁移。

提取结果按 provider、model、reader 版本和 prompt 版本缓存。重放不会再次调用模型，也
不会重复生成 ReadingCard、EvidenceItem、handoff 或完成事件。已失效 evidence 不能再次
形成 supported claim；单次证据问答遇到失效引用会返回 `unresolved=true`。

## Checkpoint 与批处理

Reader 子图包含三个节点：

1. `prepare_batch`：验证来自 Paper Search 的 handoff，定位首篇未完成论文。
2. `read_one_paper`：每次只处理一篇，成功或已知解析失败后推进 cursor。
3. `finalize_batch`：有成功 ReadingCard 时生成现有的 innovation hypothesis 并交给 Reviewer；
   全部失败时进入 `WAITING_EVIDENCE`。

缺失、坏文件、空文档、加密、OCR-required 和不支持格式属于结构化业务失败，会继续下一篇。
数据库、模型客户端或未知程序异常会向上抛出并保留当前论文 checkpoint。应用返回可恢复的
run_id；`POST /runs/{id}/continue` 或 `autoresearch continue-run RUN_ID` 使用同一 thread_id
重试。`/resume` 仍只用于人工 release interrupt。

## 本地验证

在仓库根目录运行：

    .venv\Scripts\python.exe -m ruff check src tests
    .venv\Scripts\python.exe -m pytest -W error -q
    .venv\Scripts\autoresearch.exe doctor
    node .ai-team/check.mjs --base origin/main
    git diff --check

M06 测试运行时生成 PDF/TXT，不包含真实论文或二进制 fixture。覆盖标准阅读卡十项、M05 OA/license
只读装配、全文 hash、idea 关系证据、双页 PDF 的 page-2/section/table/figure
locator、稳定 ID、缓存篡改修复、解析失败矩阵、claim-evidence 链、resolved/unresolved
单次证据问答、失效证据、对抗性模型输出、部分批次失败、全部失败，以及应用重启后的逐篇恢复。

## 合并前需项目负责人确认的产品口径

- 部分成功策略：当前只要至少一篇生成 ReadingCard 就继续 Reviewer，同时保留失败清单；
  若要求“任一失败即整批阻断”，需调整 finalize policy。
- 摘要降级：当前为兼容已有流程允许 E1 ReadingCard；若 M06 验收只接受授权全文，应改为
  无全文即 `WAITING_EVIDENCE`。
- 模型数据边界：配置 LLM 后会把有界论文原文块发送给该 OpenAI-compatible provider；上线前
  必须确认供应商、论文授权和数据合规，或增加 Reader 专用禁用开关。
- 授权审计：当前 `full_text_path` 遵循调用方“有权处理”的声明式输入合同，但没有独立授权记录，也
  没有区分本地解析与发送外部 LLM 的授权 scope。若项目负责人把它列入 M06 验收，需要先确定记录字段、
  撤销语义和默认阻断策略；E2 只表示全文证据等级，不等于版权许可。
- 章节级陪读拆分：按项目负责人确认的口径，它是独立功能块。当前保留单次问答兼容接口，不把它接入或冒充
  陪读状态机；未来独立模块复用 document/block/locator。任务编号、负责人、session 合同、
  公式/图表解析依赖和验收样例仍需项目负责人确认。
- 多 worker：当前 SQLite/profile 面向本地单进程；并发 extraction reservation 和事务 outbox
  属于生产存储/M04-05 范围，不能把本实现宣称为多 worker exactly-once。
