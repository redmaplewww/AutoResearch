# AutoResearch Web

Next.js 项目证据工作台，覆盖项目、Idea、论文搜集、论文阅读、综合、研究报告、任意主题 scientific-review、论文升级、实时版本修改、审核、项目文件、知识证据与能力诊断。

## 启动

先启动仓库根目录的 FastAPI（默认 `127.0.0.1:8010`），然后：

```powershell
cd web
npm.cmd install
npm.cmd run dev
```

打开 `http://127.0.0.1:3000/projects`。如果后端使用其他地址，复制 `.env.example` 为未提交的 `.env.local` 并修改 `AUTORESEARCH_API_URL`。

## 数据边界

- `/backend/api/v1/*` 由 Next.js 同源代理到 AutoResearch FastAPI。
- 未配置模型或网络检索时，生成/检索按钮禁用并显示原因；项目、本地文件和已有产物仍可使用。
- Idea、Brief、论文、阅读卡、综合、报告、稿件版本和审核全部写入后端规范存储。
- “论文写作”中的 scientific-review 直接接收主题与写作约束，不提供领域包选择；情境记忆、稿件和质检产物都从正式 Writer Agent 运行读取。
- 长综述仍是同步持久化调用。浏览器与同源代理允许最多约 12 分钟；连接中断时刷新页面，从运行历史查询后端终态，不自动重复生成。
- 论文编辑保存为新版本，不覆盖原稿；未人工确认的研究报告不能升级为论文稿。
- 正式界面没有 demo fixture 或静态假对话。

## 验证

```powershell
npm.cmd run lint
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
```
