# 拾光衣橱 OPS · SPEC v3（生产向多店）

版本：v3.0  
状态：P1–P5 已实现（Redis/ARQ worker 需部署环境提供 Redis；向量检索等明确非目标未实现）  
基线：[`docs/SPEC.md`](SPEC.md) v2.0（当前代码已实现）  
成熟度目标：生产向多店——租户/店铺隔离、正式登录、Agent 记忆与审计、任务队列、可观测性  
数据层：生产默认 **Postgres**；本地开发可用 SQLite 兼容模式（同一套 Alembic 迁移）

---

## 1. Context

### 1.1 背景

v2 已交付单店服饰运营工作台：5 岗位、24 任务、京东/淘宝选品、飞书告警、小红书发布闭环。面向演示与单机联调足够，但作为团队生产系统存在结构性缺口。

### 1.2 现状问题

```text
Vue opsStore.history ──ephemeral──► 刷新丢失
         ▲
         │ HTTP once
POST /tasks/execute ──► task_engine ──► fixtures ──► TaskResult（不落库）

SQLite ◄── catalog / inventory / alerts / content services（真实持久化）
              ▲
              └── 任务处理器未使用
```

| 优先级 | 缺口 | 证据 |
| --- | --- | --- |
| P0 | 无 Agent 记忆 | 前端 `opsStore.history` 仅内存；`task_engine` 不写库；失败不归档 |
| P0 | 双执行路径 | `tasks/*` 读 fixtures；`services/*` 写 DB；任务「同步」可能无副作用 |
| P0 | 无身份与租户 | `role_id` 客户端自报；REST 变更无鉴权；无 `store_id` |
| P1 | 数据层脆弱 | 无迁移；`init_db` 每次种子 `INSERT OR REPLACE`；竞品快照 id 含时间戳膨胀 |
| P1 | 调度/可观测不足 | 单进程 asyncio 间隔；无 request_id、指标、结构化审计 |

### 1.3 Goals

1. 多店数据隔离：同租户不同店铺互不可见。
2. 正式登录与能力鉴权：任务与 REST 共用权限矩阵。
3. 会话记忆可追问：运行历史持久化，工作记忆可注入下次执行。
4. 任务 = 真实副作用：有副作用的任务必须调用对应服务。
5. 可审计、可观测、可水平扩展 worker。

### 1.4 Non-Goals（v3 明确不做）

- 多区域 / 多活部署
- 完整 LLM 自主规划与工具链式 Agent
- 自建向量库 / 嵌入式 RAG（仅预留 `memory_items` 扩展位）
- 抖音 / 视频号 / 淘宝逛逛真实发布（接口继续预留）
- 将 v2 的 `/api` 立即删除（保留兼容层至少一个小版本）

---

## 2. 目标架构

```text
Vue 3 SPA
  → /api/v1 (AuthZ Middleware + request_id)
  → routers/{auth,tasks,catalog,alerts,inventory,content,integrations,memory}
  → TaskOrchestrator + Domain Services + MemoryService
  → Integrations (JD / Taobao / Feishu / Xiaohongshu)
  → Postgres
  → ARQ Workers (Redis) ← 定时与长任务
  → Logs / Metrics / Traces
```

### 2.1 目标包结构

```text
backend/app/
  api/
    deps.py                 # CurrentUser, StoreContext, require_capability
    middleware.py           # request_id, 结构化日志绑定
    routers/
      auth.py
      tasks.py
      catalog.py
      alerts.py
      inventory.py
      content.py
      integrations.py
      memory.py
      health.py
  auth/                     # 用户、JWT、密码哈希、membership
  memory/                   # sessions / runs / working_context / long_term
  services/                 # 保留；任务只调服务
  tasks/                    # 薄编排：调服务 → 映射 TaskResult
  integrations/
  jobs/                     # ARQ 任务定义与 cron
  db/
    session.py
    models.py               # SQLAlchemy / 等价 ORM
  alembic/
  config.py
  fixtures.py               # 仅 seed-once
```

### 2.2 与 v2 的关系

| 组件 | v2 | v3 |
| --- | --- | --- |
| API 前缀 | `/api` | `/api/v1`（`/api` 兼容代理或弃用说明） |
| 入口 | 单文件 `main.py` | lifespan + include_router |
| 任务 | fixtures 叙事 | 服务编排 + 真实 trace |
| 历史 | 前端内存 | `task_runs` |
| 身份 | 客户端 role | JWT + membership |
| DB | SQLite 裸 SQL | Postgres + Alembic；本地 SQLite 可选 |

---

## 3. 身份、租户与权限

### 3.1 数据模型

#### tenants

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | TEXT PK | 租户 ID |
| name | TEXT NOT NULL | 显示名 |
| status | TEXT NOT NULL | `active` / `suspended` |
| created_at | TIMESTAMPTZ | |

#### stores

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | TEXT PK | 店铺 ID |
| tenant_id | TEXT FK → tenants | |
| name | TEXT NOT NULL | 如「拾光衣橱旗舰店」 |
| platform | TEXT | 天猫 / 淘宝 / 抖音小店 等 |
| category | TEXT | 女装 / 轻户外 |
| status | TEXT | `active` / `archived` |
| created_at | TIMESTAMPTZ | |

#### users

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | TEXT PK | |
| email | TEXT UNIQUE NOT NULL | 登录名 |
| display_name | TEXT NOT NULL | |
| password_hash | TEXT NOT NULL | argon2id |
| status | TEXT | `active` / `disabled` |
| created_at | TIMESTAMPTZ | |

#### memberships

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | TEXT PK | |
| user_id | TEXT FK | |
| store_id | TEXT FK | |
| role_ids | JSON/TEXT[] | 可扮演岗位，如 `["selection","goods"]` |
| status | TEXT | `active` / `revoked` |
| created_at | TIMESTAMPTZ | |

唯一约束：`(user_id, store_id)`。

### 3.2 认证

- 本地账号密码；密码哈希 **argon2id**。
- 签发 **JWT access**（短时，建议 15–30 min）+ **refresh**（建议 7–14 天，可吊销表 `refresh_tokens`）。
- 请求头：
  - `Authorization: Bearer <access_token>`
  - `X-Store-Id: <store_id>`（除登录、列出可访问店铺外必填）
- 服务端校验：token 有效 → membership 含该 store → 解析可扮演 `role_ids`。
- **禁止**将客户端随意传入的 `role_id` 当作权威；`role_id` 仅表示「本次扮演」，必须属于 membership。

### 3.3 登录与店铺 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/auth/login` | `{email,password}` → tokens + 可访问 stores |
| POST | `/api/v1/auth/refresh` | 刷新 access |
| POST | `/api/v1/auth/logout` | 吊销 refresh |
| GET | `/api/v1/auth/me` | 当前用户 |
| GET | `/api/v1/stores` | 当前用户可访问店铺列表 |
| POST | `/api/v1/auth/assume-role` | 可选：显式切换扮演角色并写审计 |

#### 登录响应示例

```json
{
  "ok": true,
  "access_token": "...",
  "refresh_token": "...",
  "user": {"id": "u1", "email": "ops@example.com", "display_name": "阿欢"},
  "stores": [
    {"id": "store_sgyc", "name": "拾光衣橱旗舰店", "role_ids": ["selection", "content"]}
  ]
}
```

### 3.4 能力矩阵（任务 + REST 共用）

岗位仍为 v2 五类：`selection` / `goods` / `content` / `service` / `growth`。  
能力字符串与 `TaskDefinition.permission` 对齐；REST 变更接口必须声明所需能力。

| 能力 | 主要岗位 | 适用路由 / 任务 |
| --- | --- | --- |
| `market:read` | selection, growth | 趋势报告、listings 读 |
| `catalog:sync` | selection | `POST /catalog/sync`、任务 `market-sync` |
| `selection:write` | selection | 候选池生成 / rebuild |
| `competitor:read` | selection, growth | 竞品评估、对比 |
| `goods:read` / `goods:write` | goods | 上下架、商品态 |
| `stock:read` / `stock:write` | goods | 库存查、规则写、检查 |
| `promo:write` | goods | 促销配置 |
| `shop:read` | goods | 店铺概览 |
| `content:write` | content | 草稿生成 |
| `content:publish` | content | 审核、发布、poll |
| `calendar:write` | content | 内容排期 |
| `asset:read` | content | 主图卖点 |
| `faq:write` / `order:read` / `ticket:write` / `review:read` | service | 客服类任务 |
| `data:read` / `funnel:read` / `report:write` / `ads:read` / `ads:write` | growth | 投放类任务 |
| `alert:push` | selection, goods | `POST /alerts/{id}/push`（可由 stock/competitor 衍生授权） |

规则：

1. 校验顺序：认证 → store 作用域 → `permission in role.permissions` → `permission not in role.denied`。
2. 未授权统一 `403` + `error_code: CAPABILITY_DENIED`。
3. 只读健康检查、登录、平台清单可不要求业务能力，但仍需认证（health 可匿名，仅返回非敏感状态）。

### 3.5 域表租户作用域

所有业务表增加：

| 字段 | 说明 |
| --- | --- |
| `store_id` | NOT NULL，FK → stores |
| 查询 | 仓储层强制 `WHERE store_id = :current_store` |
| 写入 | 禁止客户端覆盖为其他 store |

覆盖表：`sync_runs`、`market_listings`、`selection_candidates`、`competitor_snapshots`、`inventory_items`、`inventory_rules`、`alerts`、`content_drafts`、`publish_jobs`、`integration_events`、`agent_sessions`、`task_runs`、`session_context`、`memory_items`、`audit_events`。

---

## 4. 记忆系统

### 4.1 分层模型

| 层 | 表 | 用途 | 生命周期 |
| --- | --- | --- | --- |
| 会话 | `agent_sessions` | 对话线程 | 用户归档 / 软删 |
| 运行 | `task_runs` | 每次执行成功与失败 | 长期保留（可冷归档策略后续） |
| 工作记忆 | `session_context` | 当前线程引用的业务实体 | 随会话；可被任务更新 |
| 长期记忆 | `memory_items` | 偏好 / 事实 / 决策 / 产物 | 可设 `expires_at` |

v3 **不实现**向量嵌入检索；长期记忆用结构化 key-value，Postgres 可选 `tsvector` 全文检索。

### 4.2 表结构（字段级）

#### agent_sessions

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | TEXT PK | |
| store_id | TEXT NOT NULL | |
| user_id | TEXT NOT NULL | 创建者 |
| role_id | TEXT NOT NULL | 会话默认扮演角色 |
| title | TEXT | 可由首条指令截断生成 |
| status | TEXT | `active` / `archived` |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

索引：`(store_id, user_id, updated_at DESC)`。

#### task_runs

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | TEXT PK | |
| store_id | TEXT NOT NULL | |
| session_id | TEXT FK | 可空（兼容无会话的一次性执行） |
| user_id | TEXT NOT NULL | |
| role_id | TEXT NOT NULL | |
| task_id | TEXT | 识别到的任务；失败未识别可空 |
| command | TEXT NOT NULL | |
| ok | BOOLEAN NOT NULL | |
| error_code | TEXT | |
| error | TEXT | 对客户端安全的文案 |
| result_json | JSONB/TEXT | 成功时的 TaskResult |
| trace_json | JSONB/TEXT | 真实步骤数组 |
| dry_run | BOOLEAN DEFAULT false | |
| duration_ms | INTEGER | |
| created_at | TIMESTAMPTZ | |

索引：`(session_id, created_at DESC)`、`(store_id, created_at DESC)`、`(store_id, user_id, created_at DESC)`。

#### session_context

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| session_id | TEXT PK FK | |
| store_id | TEXT NOT NULL | |
| payload | JSONB/TEXT NOT NULL | 见下 |
| updated_at | TIMESTAMPTZ | |

`payload` 约定：

```json
{
  "sku_ids": ["F1001"],
  "candidate_ids": ["cand_..."],
  "listing_ids": ["jd:..."],
  "draft_ids": ["draft_..."],
  "job_ids": ["job_..."],
  "sync_run_ids": ["sync_..."],
  "alert_ids": ["alert_..."],
  "notes": "可选自由文本摘要"
}
```

#### memory_items

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | TEXT PK | |
| store_id | TEXT NOT NULL | |
| user_id | TEXT | 可空：店铺级共享记忆 |
| role_id | TEXT | 可空：跨岗位共享 |
| type | TEXT | `preference` / `fact` / `decision` / `artifact` |
| key | TEXT NOT NULL | 如 `default_platform`、`focus_category` |
| value | JSONB/TEXT NOT NULL | |
| source_run_id | TEXT | 来源 task_run |
| expires_at | TIMESTAMPTZ | 可空 |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

唯一约束：`(store_id, COALESCE(user_id,''), COALESCE(role_id,''), key)`。

### 4.3 执行时记忆注入

`ExecuteTaskRequest`（v3）：

```json
{
  "session_id": "sess_...",
  "role_id": "selection",
  "command": "基于上次候选再筛外套",
  "task_id": null,
  "dry_run": false
}
```

编排器伪代码：

```python
def execute_task(user, store, payload):
    assert payload.role_id in user.membership.role_ids
    session = get_or_create_session(...)
    memory = {
        "prior_runs": summarize_runs(session.id, limit=5),  # id/task/verdict/key metrics only
        "working": load_session_context(session.id),
        "long_term": load_memory_items(store.id, user.id, payload.role_id),
    }
    ctx = {
        "command": payload.command,
        "role_id": payload.role_id,
        "user": user,
        "store": store,
        "session_id": session.id,
        "dry_run": payload.dry_run,
        "memory": memory,
        "trace": TraceRecorder(),
    }
    # resolve task → check capability → handler(ctx) → persist task_run (ok/fail)
    # handlers may call memory.update_working(...) / memory.upsert_item(...)
```

约束：

- `prior_runs` 只注入摘要，不注入完整 `result_json`，避免上下文膨胀。
- 默认 `prior_runs` N=5；可通过配置 `MEMORY_PRIOR_RUNS_LIMIT` 调整。
- 失败执行同样写入 `task_runs`（`ok=false`）。

### 4.4 记忆 API

| 方法 | 路径 | 能力 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/v1/sessions` | 已登录 | 创建会话 `{role_id, title?}` |
| GET | `/api/v1/sessions` | 已登录 | 当前用户当前店会话列表 |
| GET | `/api/v1/sessions/{id}` | 已登录 | 详情 |
| POST | `/api/v1/sessions/{id}/archive` | 已登录 | 归档 |
| GET | `/api/v1/sessions/{id}/runs` | 已登录 | 会话运行历史 |
| GET | `/api/v1/runs` | 已登录 | 店铺级运行历史（可按 role/user 过滤） |
| GET | `/api/v1/sessions/{id}/context` | 已登录 | 工作记忆 |
| PUT | `/api/v1/sessions/{id}/context` | 已登录 | 合并更新 working payload |
| GET | `/api/v1/memory-items` | 已登录 | 长期记忆列表 |
| POST | `/api/v1/memory-items` | 已登录 | 创建/覆盖 |
| DELETE | `/api/v1/memory-items/{id}` | 已登录 | 删除 |

### 4.5 前端行为

- 登录后选择店铺；本地仅缓存 token，历史一律 API。
- 「新会话 / 继续会话」；历史面板拉 `sessions/{id}/runs`。
- 失败结果进入历史。
- 去掉「后端鉴权」仅指角色匹配的误导文案；展示真实能力与 403 原因。

---

## 5. 统一任务编排

### 5.1 规则

1. **有副作用**的任务必须调用对应 `services/*`，再映射为 `TaskResult`：
   - `market-sync` → `catalog.sync_market_data`
   - `selection-candidates` → `catalog.build_candidates`（或读已有候选）
   - `competitor-watch` → `competitor.evaluate_competitors`
   - `inventory-alert` / `size-break-alert` → `inventory.check_inventory`
   - `xhs-publish` / `publish-status` → `content` + `publisher`
2. **纯分析**任务优先读 DB；DB 空才允许 seed fallback，并在 `warnings` 标注 `data_source=seed`。
3. `dry_run=true`：生成方案与校验，不调用外部推送/发布，不写会产生外部副作用的状态（可写本地 draft 预览则需文档标明）。
4. `trace` 由 `TraceRecorder` 追加真实步骤，禁止硬编码「舞台 trace」。

#### 真实 trace 条目形状

```json
{
  "label": "catalog.sync_market_data",
  "detail": "platform=jd source=seed records=12",
  "state": "done",
  "duration_ms": 42
}
```

状态：`running` / `done` / `error` / `skipped`。

### 5.2 任务 ↔ 服务映射（副作用类）

| task_id | 服务 | 副作用 |
| --- | --- | --- |
| `market-sync` | `services.catalog.sync_market_data` | 写 `sync_runs` / `market_listings` |
| `selection-candidates` | `build_candidates` 或 list | 写/读 `selection_candidates` |
| `competitor-watch` | `evaluate_competitors` | 写 `alerts`，可选推飞书 |
| `inventory-alert` | `check_inventory` | 写 `alerts`，可选推飞书 |
| `size-break-alert` | `check_inventory`（断码维度） | 同上 |
| `xhs-publish` | `create_draft` + `submit_publish` | 草稿/发布任务 |
| `publish-status` | `get_job` / `poll_jobs` | 可能更新 job 状态 |

其余任务读店铺域数据或（过渡期）fixtures，但不得假装已写外部系统。

### 5.3 TaskResult 兼容

继续复用 v2 Pydantic `TaskResult`：`title/subtitle/verdict/metrics/sections/warnings/actions/trace/confidence`。  
新增可选字段（向后兼容）：

| 字段 | 说明 |
| --- | --- |
| `run_id` | 对应 `task_runs.id` |
| `session_id` | |
| `data_sources` | 如 `["db","seed"]` |

---

## 6. 数据层与迁移

### 6.1 引擎

- 生产：`DATABASE_URL=postgresql+psycopg://...`
- 本地：`sqlite:///backend/data/apparel_ops.db` 或 Postgres via Docker
- **Alembic** 管理全部 schema 变更；禁止运行时 `CREATE TABLE IF NOT EXISTS` 作为唯一迁移手段

### 6.2 种子策略

- 默认 `OPS_SEED=false` / `SEED_ON_INIT=false`
- 仅空库或显式 `OPS_SEED=true` 灌入演示数据
- 禁止在每次服务入口 `INSERT OR REPLACE` 覆盖运营数据
- 竞品快照：稳定业务键 `(store_id, competitor_id, captured_at::date)` 或版本号 upsert，禁止 `id = competitor_id + timestamp` 无界膨胀

### 6.3 域表示例对齐（相对 v2 补全）

`inventory_items` / 商品主数据补齐：

| 字段 | 说明 |
| --- | --- |
| price | 售价 |
| cost | 成本 |
| sales_30d | 30 日销量 |
| rating / reviews | 评价 |
| material / season | 服饰属性 |
| status | `on_sale` / `off_sale` / `draft` |

建议拆 `products`（SPU/SKU 主数据）与 `inventory_items`（库存快照），v3 实现阶段可先宽表后规范化。

### 6.4 索引

- `market_listings (store_id, captured_at)`
- `market_listings (store_id, platform, item_id)` UNIQUE
- `alerts (store_id, dedupe_key, created_at)`
- `publish_jobs (store_id, status)`
- `task_runs (session_id, created_at)`
- `memberships (user_id, store_id)` UNIQUE

### 6.5 事务

- 发布：更新 draft 状态 + 创建 job 同事务
- 告警创建 + 去重检查同事务；推送结果异步更新 `pushed_at` / `push_status`

---

## 7. 任务队列与调度

### 7.1 选型

- **Redis + ARQ**（与 FastAPI asyncio 契合）
- API 进程只入队；worker 进程执行长任务与 cron

### 7.2 Job 清单

| Job | 触发 | 说明 |
| --- | --- | --- |
| `catalog.hot_sync` | cron：每 2h，09:00–23:00 | 按 store 配置的热销词 |
| `catalog.routine_sync` | 每 6h | 常规候选词 |
| `catalog.daily_snapshot` | 每日 02:00 | 类目快照 |
| `alerts.evaluate_competitors` | 可配置 | 竞品评估 |
| `inventory.check` | 可配置 | 库存/断码 |
| `content.poll_publish_jobs` | 每 5 min | 发布状态轮询 |
| `alerts.push` | 事件入队 | 单条推送，带幂等 key |

均带 `store_id`；支持多 worker。

### 7.3 幂等与锁

- 分布式锁：`lock:job:{store_id}:{job_name}`
- 告警去重窗口保留 v2 的 30 分钟（`ALERT_DEDUPE_MINUTES`），键含 `store_id`
- 发布 poll：按 `job_id` 乐观状态机，避免双 worker 双写

### 7.4 店铺级调度配置

表 `store_job_configs`（可选 v3.1，v3 可用环境默认 + JSON 覆盖）：

| 字段 | 说明 |
| --- | --- |
| store_id | |
| job_name | |
| enabled | |
| cron_or_interval | |
| params | keywords、promotion_factor 等 |

---

## 8. 可观测与审计

### 8.1 请求链路

- 中间件生成 / 透传 `X-Request-Id`
- JSON 日志字段：`request_id`、`user_id`、`store_id`、`path`、`status`、`duration_ms`

### 8.2 audit_events

| 字段 | 说明 |
| --- | --- |
| id | |
| store_id | 可空（login 级） |
| user_id | |
| action | `login` / `assume_role` / `approve` / `publish` / `push` / `rule_change` / `catalog_sync` |
| target_type / target_id | |
| payload | JSON 摘要 |
| request_id | |
| created_at | |

保留 `integration_events` 记录适配器原始回执；审计表面向人读合规。

### 8.3 Health

`GET /api/v1/health`：

```json
{
  "status": "ok",
  "version": "3.0.0",
  "checks": {
    "database": "ok",
    "redis": "ok",
    "feishu": {"mode": "test"},
    "xiaohongshu": {"mode": "test"},
    "jd": {"configured": false},
    "taobao": {"configured": false}
  }
}
```

### 8.4 指标（最低集）

- `catalog_sync_total{store,source,status}`
- `alert_push_total{store,status}`
- `publish_job_total{store,status}`
- `task_execute_duration_ms`（p95）
- `auth_fail_total`

实现可选 Prometheus 导出或结构化日志计数；Spec 要求可聚合，不绑定具体厂商。

---

## 9. API 表面（v1）

### 9.1 版本与兼容

- 新路由一律 `/api/v1/...`
- v2 `/api/...`：兼容层转发或文档标明 Deprecated；移除需另开 minor 版本说明
- 全局异常处理：不向客户端返回堆栈；内部打日志

### 9.2 核心 API 表

| 方法 | 路径 | 能力 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | 匿名 | 健康检查 |
| POST | `/api/v1/auth/login` | 匿名 | 登录 |
| POST | `/api/v1/auth/refresh` | refresh | 刷新 |
| GET | `/api/v1/auth/me` | 登录 | 当前用户 |
| GET | `/api/v1/stores` | 登录 | 可访问店铺 |
| GET | `/api/v1/bootstrap` | 登录+店 | 岗位、KPI、任务元数据、权限摘要 |
| POST | `/api/v1/tasks/execute` | 任务对应能力 | 执行；写 `task_runs` |
| POST | `/api/v1/catalog/sync` | `catalog:sync` | 同步（可入队） |
| GET | `/api/v1/catalog/listings` | `market:read` | 列表 |
| GET | `/api/v1/catalog/candidates` | `market:read` 或 `selection:write` | **只读** |
| POST | `/api/v1/catalog/candidates/rebuild` | `selection:write` | 重算候选 |
| GET | `/api/v1/inventory` | `stock:read` | 库存 |
| POST | `/api/v1/inventory/rules` | `stock:write` | 规则 |
| POST | `/api/v1/inventory/check` | `stock:read` | 检查（推送另需 `alert:push` 或同权） |
| GET | `/api/v1/alerts` | 登录+相关读能力 | 告警列表 |
| POST | `/api/v1/alerts/evaluate-competitors` | `competitor:read` | 评估 |
| POST | `/api/v1/alerts/{id}/push` | `alert:push` | 重推 |
| POST | `/api/v1/content/drafts` | `content:write` | 生成草稿 |
| GET | `/api/v1/content/drafts` | `content:write` 或 publish | 列表 |
| POST | `/api/v1/content/drafts/{id}/approve` | `content:publish` | 审核 |
| POST | `/api/v1/content/publish` | `content:publish` | 提交发布 |
| GET | `/api/v1/content/jobs` | `content:publish` | 队列 |
| GET | `/api/v1/content/jobs/{id}` | `content:publish` | 单条 |
| POST | `/api/v1/content/jobs/poll` | `content:publish` | 手动轮询 |
| GET | `/api/v1/content/platforms` | 登录 | 平台清单 |
| GET | `/api/v1/integrations/feishu/status` | 登录 | 飞书状态 |
| * | `/api/v1/sessions...` / `memory-items...` | 见 §4.4 | 记忆 |

### 9.3 破坏性修正（相对 v2）

| v2 | v3 |
| --- | --- |
| `GET /catalog/candidates` 内调用 `build_candidates()` 写入 | GET 只读；写入改 `POST .../rebuild` |
| 执行任务无 `session_id` | 推荐必填；过渡期可空但仍写 run |
| 无鉴权变更 API | 全部变更需 JWT + 能力 |
| 错误可能带异常原文 | 统一安全错误码 |

### 9.4 执行成功响应示例

```json
{
  "ok": true,
  "result": {
    "run_id": "run_...",
    "session_id": "sess_...",
    "task_id": "market-sync",
    "task_name": "京东淘宝数据同步",
    "role_id": "selection",
    "role_name": "选品运营",
    "command": "同步京东淘宝选品数据",
    "executed_at": "2026-12-12T12:00:00+08:00",
    "data_sources": ["db"],
    "title": "...",
    "verdict": {"label": "...", "tone": "good", "text": "..."},
    "metrics": [],
    "sections": [],
    "warnings": [],
    "actions": [],
    "trace": [
      {"label": "resolve_task", "detail": "market-sync", "state": "done", "duration_ms": 1},
      {"label": "catalog.sync_market_data", "detail": "source=seed records=12", "state": "done", "duration_ms": 35}
    ],
    "confidence": 0.82
  }
}
```

---

## 10. 前端改造要点

1. **登录页**：邮箱密码；成功后选择店铺写入 `X-Store-Id`。
2. **API 客户端**：自动带 `Authorization` + `X-Store-Id`；401 触发 refresh 或回登录。
3. **能力门控**：无 `content:publish` 隐藏/禁用发布与审核；无 `catalog:sync` 禁用同步按钮。
4. **会话 UX**：侧栏会话列表；新会话清空工作区但保留店铺；历史来自服务端。
5. **多店切换**：切换 `X-Store-Id` 后重拉 bootstrap、告警、发布队列、会话。
6. **状态文案**：不再声称「后端鉴权」除非 JWT+能力已启用。

---

## 11. 配置与密钥

延续 v2：外部凭证只来自环境变量。v3 新增：

| 变量 | 说明 |
| --- | --- |
| `DATABASE_URL` | Postgres / SQLite |
| `REDIS_URL` | ARQ |
| `JWT_SECRET` | 必填（生产） |
| `JWT_ACCESS_TTL_SECONDS` | 默认 1800 |
| `JWT_REFRESH_TTL_SECONDS` | 默认 604800 |
| `OPS_SEED` | 默认 false |
| `MEMORY_PRIOR_RUNS_LIMIT` | 默认 5 |
| `ENABLE_SCHEDULER` | 改为「启用 ARQ cron」语义 |
| `ALERT_DEDUPE_MINUTES` | 沿用 |

禁止把密钥写入前端或仓库。

---

## 12. 合规（继承并强化 v2）

- 公开采集默认关闭；遵守 robots.txt；不绕过登录/验证码/风控。
- 不采集用户隐私与登录态。
- 测试模式回执必须标注 `test_mode` /「未真实发布」。
- 审计保留 approve / publish / push / rule_change。
- 多店隔离测试为发布门禁。

---

## 13. v2 → v3 差异对照

| 维度 | v2（已实现） | v3（本 Spec） |
| --- | --- | --- |
| 部署形态 | 单店演示 | 多租户多店生产向 |
| 认证 | 无 | JWT + argon2 + refresh |
| 授权 | 任务 role 匹配（可伪造） | membership + 能力矩阵覆盖 REST |
| Agent 历史 | 前端内存 20 条 | `task_runs` 持久化，失败也存 |
| 会话 | 无 | `agent_sessions` + working/long-term memory |
| 任务数据源 | fixtures | 服务/DB；seed 仅 fallback |
| API | `/api` 单文件 | `/api/v1` 分路由 |
| candidates GET | 有副作用 | 只读；rebuild 分离 |
| DB | SQLite 无迁移 | Postgres + Alembic；SQLite 可选 |
| 种子 | 每次 init 覆盖风险 | seed-once |
| 调度 | 进程内 asyncio | Redis + ARQ + 分布式锁 |
| 可观测 | 基本无 | request_id、审计、health、指标 |
| 前端 | 无登录 | 登录、店切换、能力门控、服务端历史 |

---

## 14. 分阶段 Roadmap

| Phase | 内容 | 退出标准 |
| --- | --- | --- |
| **P0** | Spec 定稿 + 数据模型/API 契约冻结 | 本文档评审通过 |
| **P1** | Auth + store 作用域 + Alembic + 停止破坏性 re-seed | 登录后无 store 头拒绝；种子不覆盖 |
| **P2** | Memory（sessions/runs/context/items）+ 前端接历史 | 刷新后历史仍在；失败可查 |
| **P3** | 任务→服务统一编排 + 真实 trace | `market-sync` 与 REST sync 同源写库 |
| **P4** | ARQ 队列/调度 + 可观测 + audit_events | 双 worker 告警不双推 |
| **P5** | 多店 UX、健康检查、权限矩阵自动化测试 | §15 验收清单全绿 |

建议顺序不可跳过 P1→P3 的数据正确性；队列可与 P3 部分并行，但幂等依赖 store 作用域完成。

---

## 15. 验收标准

1. **多店隔离**：用户 A/B 同租户不同店，listings / alerts / sessions / runs 互不可见。
2. **记忆持久化**：刷新浏览器后历史仍在；失败 run 可按 `error_code` 查询。
3. **可追问**：会话内后续指令可读取 `session_context` 中的 SKU/候选 ID。
4. **任务真实性**：执行「京东淘宝数据同步」写入 `sync_runs` / `market_listings`，与 `POST /catalog/sync` 同源。
5. **鉴权**：无能力用户调用 `publish` / `push` / `sync` 返回 403 `CAPABILITY_DENIED`。
6. **种子安全**：已有运营数据的库启动且 `OPS_SEED=false` 时不被覆盖；迁移可重复执行。
7. **队列幂等**：双 worker 在同一 `dedupe_key` 窗口内不重复成功推送告警。
8. **测试门禁**：
   - authz 矩阵（任务 + REST）
   - 多店隔离
   - task ↔ service 集成
   - 记忆 API
   - 队列幂等 / 锁
9. **可观测**：任意变更请求日志含 `request_id`；`/health` 反映 DB/Redis/适配器模式。
10. **兼容**：v2 客户端在兼容层或迁移说明下有明确升级路径。

---

## 16. 测试计划（实现阶段）

| 套件 | 覆盖 |
| --- | --- |
| `tests/test_auth.py` | 登录、refresh、吊销、错误密码 |
| `tests/test_authz_matrix.py` | 每条变更路由 × 有/无能力 |
| `tests/test_tenancy.py` | 跨 store 读写拒绝 |
| `tests/test_memory.py` | session/run/context/items；失败落库 |
| `tests/test_task_orchestration.py` | 副作用任务写库；dry_run 无外发 |
| `tests/test_jobs_idempotency.py` | 双消费者告警/poll |
| 前端 | 登录流、店切换、历史回放、403 展示 |

---

## 17. 文档维护

- 实现每完成一个 Phase，在本文档文首「状态」更新为 `P1 进行中` / `部分实现` 等。
- v2 [`SPEC.md`](SPEC.md) 保持「已实现基线」，重大行为变更以 v3 为准并回链。
- OpenAPI：实现后由 FastAPI 导出 `/api/v1/openapi.json`，与本章 API 表对齐。
