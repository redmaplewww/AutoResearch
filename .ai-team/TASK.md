# Current Task

- ID: `AR-010`
- Title: `将可追溯的 M06 论文读取接入主 Research LangGraph`
- Status: `handoff`
- Owner: `kyle`
- Next owner: `kyle/项目评审`

## Goal

把调用方显式提供并声明有权处理的本地、可提取文本论文转换为可定位、可校验、可追问的阅读证据，
并接入主
Research LangGraph。当前切片承诺全文解析、稳定 locator、标准 ReadingCard 十项合同、
claim-evidence 绑定、单次证据问答和论文级失败恢复；章节级阅读陪跑仍是独立功能块。

## Acceptance scenarios

- [x] 多页 PDF 被解析为稳定文档块，第二页结果保留第二页 locator 和全文 checksum。
- [x] ReadingCard 中的结构化 claim 可通过 evidence ID 回溯到同一论文和有效原文块；仅有元数据或
      摘要时不会冒充全文证据。
- [x] 单次论文问答只从可定位原文句子中选择答案；来源不支持时返回 `unresolved=true`。
- [x] Paper Reader 子图在 `ResearchState` 中保存有界的论文级进度，重放时不复制已完成阅读产物，
      checkpoint 中不保存全文。
- [x] 缺失、损坏、空白、加密、需要 OCR 或不支持的文档产生结构化诊断；同批一篇失败不会抹掉
      已成功论文。
- [x] 现有 CLI/API 保持兼容，业务 Agent 仍严格为五个，离线 Ruff、pytest、doctor 和任务检查通过。
- [x] 标准 ReadingCard 覆盖规范引用、版本、M05 OA/许可快照、全文 hash、研究问题/作者主张、
      方法与实验要素、精确结果定位、适用边界、复现资源、idea 关系、创新分栏、待补读项、置信度及
      审核状态；事实项均复用可回查的 claim/evidence/locator。
- [ ] 章节级 checkpoint、暂停/恢复和按当前段落装配上下文属于独立功能块，当前没有实现，也不计入
      本切片完成项。

## Invariants

- 业务 Agent 始终保持五个。解析、locator 校验、证据持久化和 checkpoint 记账是确定性服务或节点，
  不伪装成额外 Agent。
- 不绕过付费墙，不提交凭据、私有/完整论文、原始提示词或模型原始输出；测试只使用运行时生成的
  fixture。
- 全文和无界文本块不得进入 `ResearchState` 或 `HandoffEnvelope`；图状态只保存稳定 ID、有界摘要、
  进度和诊断。
- 模型可以理解给定原文块，但不能编造页码、章节、block locator、evidence ID、证据等级或状态迁移。
- 来源缺失或 provenance 无效时必须 fail closed；摘要/题录降级必须显式标注，不能取得全文证据等级。
- 当前不重做 M05 检索/OA/许可，不重做 M07 创新挖掘，也不实现 OCR、复杂表格/公式解析、
  Web UI 或生产存储。
- 现有 `POST /papers/{id}/questions` 仅为无会话的单次证据问答兼容接口，不得在文档或验收中称为
  “章节级阅读陪跑”。

## Decisions

- 本任务基于 `main` 提交 `46fbd7a`；开放中的 AR-008 V2 仍是明确集成风险，不能静默采用其合同设计。
- 首个切片支持调用方显式提供并声明有权处理的本地 born-digital PDF、UTF-8 TXT 和 Markdown。扫描 PDF 返回
  `ocr_required`，不伪造正文。
- 复用现有父图和 SQLite checkpointer，在原 Paper Reader 内扩展子图，不增加第六个业务 Agent。
- 保持已有 `ReadingCard`/`ReadingAnswer` 消费方兼容，同时增加有类型的 provenance 和 claim 绑定。
- 按项目负责人确认的口径把章节级阅读陪跑视为独立功能块：不删除现有单次问答接口，不在本任务中实现陪读会话，
  并保留 parser/block/locator 作为未来陪读模块可复用的底座。
- 按 M05 PR 当前合同，M05 只保存独立 `paper_open_access` 记录，包含 OA 状态、合法全文入口和
  license，不修改 `PaperRecord`、不下载 PDF。M06 只按 `paper_id` 读取该记录作为卡片元数据，绝不把
  `fulltext_url` 当作 `full_text_path`；正文仍只来自显式提供的本地文件。

## Completed

- 增加解析文档、文档块、locator、读取诊断、claim 绑定、ReadingCard/ReadingAnswer 扩展和 Reader 进度合同。
- 增加基于内容寻址的 PDF/TXT/Markdown 解析器，保存页/块定位、原文 checksum、缓存完整性校验、
  大小/页数/字符上限、摘要降级和显式失败类型。
- 重构 `PaperReaderService`：缓存抽取 profile，验证模型返回的 block/quote/claim，构建逐 claim 证据，
  拒绝失效证据，并只从可定位原文句子回答单次问题。
- 把原单节点 Reader 改为 `prepare_batch -> read_one_paper -> finalize_batch`，记录逐篇游标并通过父图
  checkpointer 恢复；未知异常使用同一 `thread_id` 的 continue 路径。
- 增加 `POST /runs/{run_id}/continue` 和 `autoresearch continue-run`；`resume` 仍只处理人工中断。
- 增加双页 PDF 精确定位、解析失败、缓存篡改、摘要降级、失效证据、对抗模型输出、问答负例、
  批次部分/全部失败、幂等重放和应用重启恢复测试。
- 补齐标准 ReadingCard 十项结构：规范引用快照、显式论文版本、M05 OA/许可快照、全文 SHA-256、
  研究问题/作者主张、方法/数据集/基线/变量/指标、关键结果、适用范围/假设/局限/失败案例、复现资源
  与缺失项、idea 关系、作者创新/Reader 推断创新分栏、待补读引用、置信度和待审核 evidence 集。
- locator 新增章节、表和图标签；只有原文能识别标签时才填写，并与页码、block、字符偏移一起回查。

## Pending

- 项目负责人需确认非 `pending` 的阅读卡审核由哪个角色写入、允许哪些状态迁移；当前 Reader 只建立
  `pending` 状态和待审核 evidence ID，不冒充人工或 Reviewer 已审核。
- 项目负责人需确认是否在 M06 验收中要求独立的用户授权记录及“本地解析/发送外部 LLM”分 scope 门禁；当前
  `full_text_path` 只执行调用方声明式合同，没有独立授权审计记录，E2 仅表示全文证据等级而非版权许可。
- 项目负责人和检索负责人需确认论文版本由检索、显式导入还是人工补录；当前合同支持版本枚举，来源未提供时
  明确保存 `unknown` 和待补读项，不用 DOI/URL 猜测正式版本。
- 需为章节级阅读陪读创建独立任务范围，明确 session、章节 cursor、暂停点、恢复请求、公式/图表
  解析依赖和上下文装配规则。
- 合并前与检索负责人协调 `contracts.py`、`application.py`、API 文档和 `.ai-team/TASK.md` 的交叉改动，
  先 rebase 再共同确认 M05→M06 合同。
- 生产多 worker 的抽取占用锁和事务 outbox 仍在 M04/生产存储范围，不能宣称 exactly-once。

## Next step

先完成全量回归和代码评审，再由 kyle 把“版本来源、阅读卡审核状态迁移、摘要降级策略”三个剩余产品
口径提交项目评审。章节级陪读另开功能任务，不删除也不复用当前问答接口冒充完成。

## Verification

- [x] `.venv\Scripts\python.exe -m ruff check src tests`：通过。
- [x] `.venv\Scripts\python.exe -m pytest -W error -q`：40 项测试通过。
- [x] `.venv\Scripts\autoresearch.exe doctor`：通过；恰好注册五个业务 Agent。
- [x] `node .ai-team/check.mjs --base origin/main`：通过（使用工作区内置 Node）。
- [x] `git diff --check`：通过；仅出现 Git 的 LF/CRLF checkout 提示。

## Handoff note

- From: `kyle`
- To: `项目负责人/检索负责人/团队评审`
- Summary: 当前交付是可追溯读取底座、标准阅读卡十项、单次证据问答和论文级恢复；章节级阅读陪跑
  仍未实现且保持独立。M05 OA/license 只读接入，不下载全文；版本来源和非 pending 审核流程待项目负责人确认。
