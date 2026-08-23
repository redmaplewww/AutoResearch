# AutoResearch 研究工作台

`web/` 是 AutoResearch 的 Next.js 前端入口。它把五个业务阶段组织成一条“证据脊柱”：Idea 交流、论文搜集、论文阅读、论文写作和审核修改。证据脊柱是界面导航与状态投影，不是新的 Agent 或工作流实现。

## 运行

先在仓库根目录启动 API：

    .venv\Scripts\autoresearch.exe serve --host 127.0.0.1 --port 8010

再启动前端：

    cd web
    npm.cmd install
    npm.cmd run dev

默认打开 `http://127.0.0.1:3000`。如 API 使用其他地址，在 `web/.env.local` 设置 `AUTORESEARCH_API_URL`；该文件不得提交。

## 五阶段能力

| 阶段 | 可操作能力 | 数据边界 |
|---|---|---|
| Idea 交流 | 追加研究约束、创建项目、启动 run | 对话先进入本地 idea 草稿；点击启动后才调用 `/projects` 与 `/runs` |
| 论文搜集 | 搜索/过滤、题录候选、研究队列、seed paper 状态 | E0 界面预览和未核验手工题录不会提交；外部检索成功只以后端 run 为准 |
| 论文阅读 | 文献切换、摘要/状态、证据限定问答 | 只有后端返回的 paper ID 可调用 `/papers/{id}/questions`；E0 问题保持 unresolved |
| 论文写作 | 章节导航、实时编辑、字数、自动保存、版本快照、受控修订 | 自动保存只写 localStorage；受控修订调用 `/manuscripts/{id}/revisions` 并保留 release Gate |
| 审核修改 | Gate、证据覆盖、缺口、blocker、定向返回写作 | UI 不计算或覆盖 Gate，也不填充人工批准身份 |

## 状态与失败

- `API x.y.z`：健康检查成功，允许提交受控请求。
- `离线预览`：只保留界面预览和浏览器本地草稿，启动 run 被禁用。
- `blocked`：HTTP 请求成功，但工作流因证据不足 fail closed；不是网络错误。
- `E0`：预览或未核验候选，不支持科研 claim。
- `已保存到浏览器`：仅本地自动保存，不表示服务端同步。

## 验证

    npm.cmd run lint
    npm.cmd run typecheck
    npm.cmd run test
    npm.cmd run build

AR-006 还在真实本地 FastAPI listener 上验证了健康连接与 blocked run，并在 1440×1000 和 390×844 视口检查关键界面。截图位于 `evidence/ui/`，详细证据见 `evidence/AR006_WEB_EVIDENCE.md`。
