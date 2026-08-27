# Scientific-review 独立服务包

## 交付物

源码位于 `packages/scientific-review-service/`。构建命令：

    py -3.12 packages\scientific-review-service\scripts\build_release.py

生成：

- `dist/autoresearch_scientific_review-0.2.0-py3-none-any.whl`
- `dist/autoresearch-scientific-review-0.2.0.zip`
- `dist/SHA256SUMS.json`

ZIP 包含 wheel、运行说明和能力合同。wheel 携带 review 所需最小核心、
`autoresearch-scientific-review` skill、FastAPI 和 CLI，不依赖 LangGraph 主运行时。

## 独立安装

独立服务必须使用专用虚拟环境，不应与完整 AutoResearch 共用 Python 环境。wheel 内携带最小化的
`autoresearch` review core；原后端与它只通过 HTTP 合同连接，以免两个 distribution 的同名包相互覆盖。

    py -3.12 -m venv review-service-venv
    review-service-venv\Scripts\python.exe -m pip install `
      packages\scientific-review-service\dist\autoresearch_scientific_review-0.2.0-py3-none-any.whl

LLM 配置继续通过 `llm-api-config` 注入服务工作目录的 `.env.local`，或者由部署平台密钥管理器
提供 `LLM_PROVIDER`、`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。不得把密钥放入命令、源码、
镜像层或 Git。

配置独立数据边界：

    AUTORESEARCH_REVIEW_PROJECTS_DIR=F:\research\paper-projects
    AUTORESEARCH_REVIEW_DB_PATH=F:\research\var\scientific-review.sqlite3

启动：

    review-service-venv\Scripts\autoresearch-review-service.exe doctor
    review-service-venv\Scripts\autoresearch-review-service.exe serve `
      --host 127.0.0.1 --port 8020

未配置认证和 TLS，不得绑定公网地址。

## 原后端切换

在原 AutoResearch 后端设置：

    AUTORESEARCH_REVIEW_SERVICE_URL=http://127.0.0.1:8020
    AUTORESEARCH_REVIEW_SERVICE_TIMEOUT_SECONDS=650

重启原后端后，`GET /health` 应显示：

- `scientific_review_backend.mode=remote_http`
- `entry_agent=writer`
- 独立服务未真实调用前为 `configured_not_probed`，调用成功后为 `healthy`

前端仍调用原后端 `/review-runs`，无需感知部署模式。删除 URL 配置并重启即可回退进程内实现。

## API 与状态

独立服务提供：

- `GET /health`
- `POST /review-runs`
- `GET /review-runs/{review_run_id}`
- `GET /projects/{project_id}/review-runs`

状态为 pending/running/completed/failed。模型调用前先落盘；同项目幂等键重复请求返回已有运行，
改动参数后复用同一键返回 409。路径必须是项目内规范化相对路径。

topic 为必填；未知字段拒绝。`context_only` 仅从 topic、目标、约束与 corpus 生成版本化情境
记忆，新领域不需要安装或切换领域包。完整正文使用 `generate_only`，需要指定基准比较时使用
`generate_and_compare` 或 `compare_only`。

## 已验证边界

- wheel 可在干净 Python 3.12 虚拟环境安装，未安装 LangGraph。
- 安装后的真实独立 HTTP 服务能由原 FastAPI/Writer 经远程 client 调用。
- 真实受管 `glm-5.2` compare-only 两阶段执行后，provider 状态从 configured_not_probed 变为 healthy。
- 脱敏证据位于 `evidence/AR012_STANDALONE_REVIEW_LIVE.json`。
- 0.2.0 的跨领域情境与正文证据位于 `evidence/AR013_*_LIVE.json`。

当前仍是同步持久化服务：没有 durable worker queue、流式进度、认证、多租户隔离或进程中断后的
自动续跑。compare-only 模型评估也不是人工同行评议。
