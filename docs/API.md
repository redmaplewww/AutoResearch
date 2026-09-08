# FastAPI 接口

默认本地地址为 http://127.0.0.1:8010。OpenAPI 文档位于 /docs。

## 系统与项目

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | /health | 版本、五 Agent、配置安全摘要、数据库状态 |
| POST | /projects | 从 canonical 模板实例化论文项目 |
| GET | /projects/{project_id} | 读取项目记录 |
| GET | /projects/{project_id}/audit-events | 读取项目审计时间线 |

POST /projects 示例请求：

    {
      "project_id": "paper01",
      "title": "Evidence-aware research agents",
      "idea": "Evaluate evidence gates in multi-agent research."
    }

project_id 只接受小写字母、数字、下划线和连字符。已有目录返回 409，系统不覆盖项目。

## 工作流

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /runs | 启动新 LangGraph run |
| GET | /runs/{run_id} | 查看运行记录 |
| GET | /runs/{run_id}?include_checkpoint=true | 同时查看 checkpoint/next/interrupt |
| POST | /runs/{run_id}/resume | 恢复 L4 人工 interrupt |

POST /runs 可包含 seed_papers。没有真实论文时返回 201，但 run.status=blocked，这是有效的 fail-closed 业务结果，不是 HTTP 故障。

POST /runs/{id}/resume：

    {
      "approval": true,
      "reviewer": "principal-investigator",
      "note": "Evidence and manuscript reviewed."
    }

非 interrupted run 恢复返回 409。

## Scientific review workflow

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /review-runs | 通过 Writer Agent 启动持久化综述运行 |
| GET | /review-runs/{review_run_id} | 查询 completed/failed 运行与产物索引 |
| GET | /projects/{project_id}/review-runs | 列出项目综述运行 |

V2 工作台使用同一运行时的版本化适配路径：

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /api/v1/projects/{project_id}/review-runs | 用主题、目标、语言、读者、约束和模式启动 Writer scientific-review |
| GET | /api/v1/projects/{project_id}/review-runs | 列出含主题、模型、质量与产物索引的运行 |
| GET | /api/v1/projects/{project_id}/review-runs/{review_run_id}/artifacts/{key} | 只读取该运行登记且位于项目目录内的文本产物 |

`key` 不能指定任意路径；服务只接受运行回执中的产物键，并限制为项目目录内不超过 5 MiB 的 Markdown、JSON、TXT 或 YAML 文本。

POST /review-runs 示例：

    {
      "project_id": "example-review-project",
      "topic": "待研究的具体主题",
      "objective": "形成基于指定证据语料的学术综述",
      "language": "zh-CN",
      "audience": "相关领域科研读者",
      "writing_constraints": ["比较主要方法及其适用边界"],
      "mode": "generate_and_compare",
      "corpus_relative_path": "02_literature/REVIEW_CORPUS.json",
      "baseline_relative_path": "05_writing/MANUSCRIPT_REVIEW.md",
      "idempotency_key": "review-20260827-v1"
    }

topic 是必填项。Writer 会根据 topic、objective、当前 corpus 和约束生成版本化的
`ResearchContextMemory`，再规划、起草、修订和检查；无需安装、选择或切换领域包。
未知请求字段直接返回 422。mode 可为 context_only、generate_and_compare、generate_only
或 compare_only。context_only 只持久化情境记忆，适合新主题直接启动和人工检查研究结构，
不生成论文。corpus 与 baseline 只能填写
项目内规范化相对路径，绝对路径、反斜杠和 `..` 会在合同层拒绝。接口当前同步等待模型调用，
但会在调用前保存运行状态；返回 failed 是可审计业务结果，不等于成功生成。相同项目与幂等键
只执行一次。

原后端默认在进程内执行该合同。设置
`AUTORESEARCH_REVIEW_SERVICE_URL=http://127.0.0.1:8020` 后，Writer Agent 会把同一请求代理到
独立 `autoresearch-scientific-review` 服务。`/health` 中的
`scientific_review_backend.mode` 会从 `in_process` 变为 `remote_http`；远程服务不可达时
`health=unavailable`，不会仅因 URL 已配置就显示健康。独立部署说明见
`STANDALONE_SCIENTIFIC_REVIEW_SERVICE.md`。

## 证据与执行

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /evidence | 登记 EvidenceItem |
| GET | /projects/{project_id}/evidence | 列出项目证据 |
| POST | /evidence/{evidence_id}/invalidate | 追加失效状态 |
| GET | /projects/{project_id}/work-packages | 列出工作包 |
| PATCH | /work-packages/{work_package_id} | 更新 planned/in_progress/blocked/completed |
| POST | /execution/manifests | 注册通用来源绑定结果 manifest |
| GET | /projects/{project_id}/execution/manifests | 列出项目 manifest |
| POST | /execution/manifests/{manifest_id}/execute | 校验并落盘已注册结果 |
| GET | /execution/runs/{execution_id} | 读取执行记录与 artifact lineage |

工作包标记 completed 时必须提供至少一条同项目、有效的 evidence_id，否则返回 409。
公共 `ResearchResultInput` 接收 schema 名称、来源信息、opaque payload 和摘要；核心只校验
身份、JSON 有限值与 checksum，不声称执行实验或理解任意领域数据。领域分析由外部执行器完成。

## 论文阅读与写作

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /papers/{paper_id}/questions | 证据限定的陪读问答 |
| POST | /manuscripts/{manuscript_id}/revisions | 生成修改或润色版本 |
| GET | /manuscripts/{manuscript_id} | 读取稿件、证据、缺口和 release 状态 |

阅读材料不足时返回 unresolved=true，不生成猜测答案。修订不会覆盖原稿，继承 evidence IDs 和 unresolved gaps，并强制 release_ready=false。

## 领域理解（V2 工作台）

通过大量阅读建立领域理解，并固化为领域研发工作流与经验库候选。属于 V2 `/api/v1` 合同，同样接受 `Idempotency-Key` 请求头。

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /api/v1/projects/{project_id}/domain/analyses | 批量论文路径分析（结构章节、实现路径、推理路径、研究路径、领域术语、可复用做法） |
| GET | /api/v1/projects/{project_id}/domain/analyses | 列出项目内全部路径分析 |
| POST | /api/v1/projects/{project_id}/domain/playbook | 聚合路径分析，固化领域研发工作流并沉淀经验库候选 |
| GET | /api/v1/projects/{project_id}/domain/playbook | 读取最新版本的领域 playbook |

POST /domain/analyses 请求体：`{"paper_ids": ["paper_..."]}`（1–50 篇）。逐篇 fail-closed：locator 必须命中真实 `[Page N]` 或 abstract；单篇失败进入 `failures` 不阻断其他论文；已分析论文重复提交时复用（`reused: true`）。模型未配置返回 503，不生成模板替代品。

POST /domain/playbook 请求体：`{"title": "..."}`（可省略）。聚合输出固定研究阶段词表排序的工作流（频次/占比/代表动作/可选 LLM 阶段指导）、做法频次、领域术语与诚实 caveats；出现于 ≥2 篇论文的做法自动登记为经验库候选（promoted=False，晋级仍需审核+人工双批准），重复聚合按做法去重。无 LLM 时聚合降级为纯确定性输出。

## Wiki、Graph 与画像

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /knowledge/pages | 新增 WikiPage |
| POST | /knowledge/edges | 新增同分区 GraphEdge |
| GET | /knowledge/search | 分区检索，level=1 或 2 |
| POST | /profiles | 新增画像项 |
| GET | /profiles/{user_id} | 查看画像项 |

knowledge/search 参数：q、partitions、level、limit、require_evidence。

## 经验与自进化

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | /experiences | 新增经验候选 |
| POST | /experiences/{id}/promote | 审核+人工双批准晋级 |
| POST | /evolution/proposals | 生成 proposal-only 提案 |
| POST | /evolution/proposals/{id}/review | 记录审核状态 |

approved_for_manual_application 不代表系统已经修改任何代码或策略。
