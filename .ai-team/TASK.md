# Current Task

- ID: `AR-004`
- Title: `Add OA full-text discovery for M05`
- Status: `active`
- Owner: `wdwd200`
- Next owner: `maintainer/reviewer`

## Goal

在现有 M05 论文搜索链路中，为去重后的论文统一增加 Open Access（OA）全文发现能力。优先通过 Unpaywall 查询合法开放全文，未命中时使用 OpenAlex 作为 fallback；不绕过付费墙，不负责全文解析。

## Acceptance scenarios

- [x] 对每篇去重后的 `PaperRecord` 执行统一 OA 查询，而不是只处理某个特定搜索源返回的论文。
- [x] 新增独立的 OA 结果结构，不修改 `PaperRecord`；每篇论文只保留一个最新 OA 状态，并使用 `paper_id` 作为 OA 记录的唯一 `record_id`。
- [x] Unpaywall 命中合法开放全文时，记录 `open_access`、合法全文 URL、可用的 license 和最终来源。
- [x] Unpaywall 未命中时，使用 OpenAlex fallback；fallback 命中时同样返回统一 OA 结果。
- [x] 已完成查询但未发现开放全文时返回 `no_open_fulltext_found`；无法可靠完成查询时返回 `unknown`，不得把“查询失败”误判为“无 OA”。
- [x] OA 查询过程记录 `checked_sources` 和基础 diagnostics，便于排查外部服务失败。
- [x] OA 记录使用现有 `RecordStore` 持久化；同一 `paper_id` 再次检查时更新最新状态，不产生第二条当前 OA 记录。
- [x] 至少覆盖：Unpaywall 命中、OpenAlex fallback 命中、均未命中、外部服务失败、同一论文重复检查更新这 5 个离线测试场景。

## Invariants

- 不绕过付费墙、登录、订阅或访问控制。
- OA 发现只负责“是否存在合法开放全文及其入口”，不负责 PDF 下载、全文解析、ReadingCard 或 Reader 侧逻辑。
- 不把 `unknown` 当作 `no_open_fulltext_found`。
- 不虚构 OA 状态、license、全文 URL、撤稿或更正信息。
- 保持现有五业务 Agent 边界；OA 检查是 M05 内的确定性 service/resolver，不新增业务 Agent。
- 本 PR 不引入 MCP；可参考开源 MCP/Skill 的实现思路，但不改变现有 `PaperSearchService` / connector 架构。
- 不提交 token、密钥、私有来源、完整论文、原始提示或原始工具输出。

## Decisions

- OA enrichment 放在多源检索结果汇总、去重之后，确保 OpenAlex、Crossref、Semantic Scholar 等来源的最终论文都走同一套 OA 处理。
- 使用独立 `OpenAccessRecord`（名称可在实现时按项目命名规范微调），不向公共 `PaperRecord` 追加 OA 字段。
- 每篇论文只维护一个最新 OA 状态；OA 记录直接以 `paper_id` 作为 `RecordStore` 的 `record_id`。
- 第一版状态收敛为：
  - `open_access`
  - `no_open_fulltext_found`
  - `unknown`
- 第一版优先查询 Unpaywall，未命中再查询 OpenAlex。
- `license` 仅记录外部来源明确返回的值；缺失时保持 `None`。
- 撤稿、更正、复杂许可策略、严格检索质量评测不纳入本 PR。

## Completed

- 已完成 M05 现状审计，确认当前已有 OpenAlex、Crossref、Semantic Scholar 基础连接器、基础 DOI/标题去重、持久化和 Agent handoff。
- 已确认当前代码没有统一 OA/full-text/license 查询流程。
- 已确认 `PaperRecord` 只有 `full_text_path`，没有 OA 状态、合法全文 URL 或 license 字段。
- 已确认 `RecordStore.put()` 支持通过新的 `kind` 保存 OA 记录，无需为本任务新增数据库表。
- 已完成第一版 OA 数据模型、状态语义、查询顺序和最小测试范围设计。
- 已实现 `OpenAccessProvider` 协议、顺序 `OpenAccessResolver` 和 `paper_open_access` 记录 upsert。
- 已实现可选邮箱配置的 `UnpaywallProvider` 和 `OpenAlexOAProvider` fallback；未配置网络时不启用 OA enrichment。
- 已将 OA enrichment 接入 `PaperSearchService`：去重后先持久化 `PaperRecord`，再调用 resolver。
- 已新增 fake provider 离线测试和 PaperSearchService 集成测试，覆盖命中、fallback 命中、均未命中、服务失败、重复检查更新、去重持久化顺序和未配置 resolver。

## Pending

- 等待 maintainer/reviewer review 和 merge。
- 根据 review 结果决定是否另行拆分撤稿/更正、筛选/排序或更多检索源 PR。

## Next step

等待 maintainer/reviewer review 和 merge；本任务不扩展到 MCP、撤稿/更正、排序或 Reader 功能。

## Verification

- [ ] `.venv\Scripts\python.exe -m pytest -W error -q` — 25 tests passed, but command exited during pytest cache finalization because `.pytest_cache` was inaccessible (`PermissionError: [WinError 5]`)
- [x] `.venv\Scripts\autoresearch.exe doctor`
- [x] `node .ai-team/check.mjs --base origin/main` — `Result: valid`, functional progress 8/8
- [x] `.venv\Scripts\python.exe -m pytest tests/test_open_access_service.py -q` — 7 passed
- [x] `.venv\Scripts\python.exe -m pytest -q` — 25 passed
- [x] `.venv\Scripts\python.exe -m ruff check src tests` — All checks passed
- [x] `.venv\Scripts\python.exe -m pytest -W error -q -p no:cacheprovider` — 25 passed
- [x] `git diff --check` — no whitespace errors; only Windows LF/CRLF warnings

## Handoff note

- From: `user/team`
- To: `maintainer/reviewer`
- Summary: AR-004 已完成 OA model、Unpaywall/OpenAlex provider、顺序 resolver、RecordStore upsert、PaperSearchService 去重后 enrichment 和离线/集成测试；等待 review 和 merge。
