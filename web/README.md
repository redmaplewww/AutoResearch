# AutoResearch Web

Next.js 研究工作台，覆盖 idea 交流、论文搜集、论文阅读、写作实时修改与证据审核。

## 启动

先启动仓库根目录的 FastAPI（默认 `127.0.0.1:8010`），然后：

```powershell
cd web
npm.cmd install
npm.cmd run dev
```

打开 `http://127.0.0.1:3000`。如果后端使用其他地址，复制 `.env.example` 为未提交的 `.env.local` 并修改 `AUTORESEARCH_API_URL`。

## 数据边界

- `/backend/*` 由 Next.js 同源代理到现有 AutoResearch FastAPI。
- API 未连接时，界面明确显示“离线预览”；预览题录均为 E0，不构成论文证据。
- 编辑器自动保存只写浏览器 localStorage，界面显示“本地草稿”，不冒充服务端同步。
- 受控修订调用现有 `/manuscripts/{id}/revisions`，不会覆盖原稿，也不会绕过 release Gate。
