# 拾光衣橱 · 服饰店铺运营管理系统（v3）

生产向多店运营工作台：FastAPI + SQLAlchemy/Alembic + Vue 3。5 个岗位、24 项任务，统一由服务端能力矩阵鉴权；选品、库存、竞品、内容发布全部通过领域服务落库；运行历史与工作记忆持久化，支持多店隔离、Redis/ARQ 队列与审计。

规格：[SPEC v3（当前实现）](docs/SPEC-v3.md) · [SPEC v2（基线）](docs/SPEC.md)

---

## 1. 界面效果（运行中截图）

以下截图来自本地运行实例（`http://127.0.0.1:8000`），使用演示账号登录后的真实页面。

### 1.1 登录

![登录页](docs/screenshots/01-login.png)

深色科技风界面：冷蓝黑背景、青色主强调、岗位语义色统一；登录表单带明确标签与演示账号提示。

### 1.2 工作台首屏

![工作台首屏](docs/screenshots/02-dashboard.png)

登录后按店铺与当前岗位加载 KPI、任务库和能力边界。顶部可切换店铺与身份；所有按钮按服务端能力矩阵门控。

### 1.3 任务执行结果

![任务执行结果](docs/screenshots/03-result.png)

执行“京东淘宝数据同步”后，结果包含结论、关键指标、明细表格与数据来源；数据已真实写入 `sync_runs` / `market_listings`。

### 1.4 真实执行轨迹

![执行轨迹](docs/screenshots/04-trace.png)

轨迹不是舞台文案，而是 `TraceRecorder` 记录的实际步骤与耗时，例如 `catalog.sync_market_data` 的来源与条数。

---

## 2. 核心能力

| 维度 | v2 基线 | v3 当前实现 |
| --- | --- | --- |
| 认证 | 无，客户端自报 `role_id` | argon2id + JWT access/refresh，refresh 可吊销 |
| 授权 | 任务角色匹配，REST 无鉴权 | membership + 能力矩阵，REST 与任务共用 |
| 数据隔离 | 单店 | `store_id` 强制作用域，跨店互不可见 |
| Agent 历史 | 前端内存 20 条 | `task_runs` 持久化，成功与失败均落库 |
| 会话记忆 | 无 | `agent_sessions` + `session_context` + `memory_items` |
| 任务数据源 | fixtures 叙事 | 副作用任务调用领域服务，trace 为真实步骤 |
| 数据层 | SQLite 裸 SQL + 每次覆盖 seed | SQLAlchemy + Alembic，seed-once，旧库自动归档 |
| 调度 | 进程内 asyncio | Redis + ARQ cron + 分布式锁 |
| 可观测 | 基本无 | `X-Request-Id`、结构化日志、审计、health、metrics |

业务域覆盖：

- **选品运营**：京东/淘宝数据同步、候选池生成、服饰趋势报告、竞品价格监控。
- **商品运营**：商品上下架、库存预警、尺码断码、促销配置、店铺概览。
- **内容运营**：服饰文案、主图卖点、内容排期、小红书笔记生成与发布、发布状态跟踪。
- **客服运营**：FAQ、订单物流、售后工单、尺码/色差差评预警。
- **数据投放运营**：销售流量、漏斗、竞品对比、经营报告、广告预算、ROI 优化。

---

## 3. 架构与代码结构

```text
Vue 3 SPA
  → /api/v1 (AuthZ Middleware + request_id)
  → routers/{auth,tasks,catalog,alerts,inventory,content,integrations,memory,health}
  → TaskOrchestrator + Domain Services + MemoryService
  → Integrations (JD / Taobao / Feishu / Xiaohongshu)
  → Postgres（本地可 SQLite）
  → ARQ Workers (Redis) ← 定时与长任务
  → Logs / Metrics / Audit Events
```

```text
backend/
  alembic/                  # 全部 schema 变更，同一套迁移支持 SQLite/Postgres
    versions/0001_initial_v3_schema.py
  app/
    api/
      deps.py               # CurrentUser / StoreContext / require_capability
      middleware.py         # request_id、结构化访问日志
      errors.py             # 统一安全错误码
      routers/              # v1 路由 + legacy v2 兼容层
    auth/                   # argon2id、JWT、membership、能力矩阵
    db/                     # models / session / seed-once
    memory/                 # sessions / runs / context / items / TraceRecorder
    services/               # catalog / alert / competitor / inventory / content / publisher
    tasks/                  # 薄编排：handler 调服务 → TaskResult
    jobs/                   # ARQ job 定义、cron、分布式锁、入队助手
    integrations/           # JD / Taobao / Feishu / Xiaohongshu
    main.py                 # lifespan + include_router + 中间件
  tests/                    # 认证/授权/多店/记忆/编排/幂等/可观测 + v2 回归
frontend/
  src/api/client.js         # v1 客户端：token/店铺/角色头，401 自动刷新
  src/stores/opsStore.js    # 登录、店铺、会话、能力门控、服务端历史
  src/components/           # 任务卡片、结果面板、轨迹、告警、发布队列等
  tests/                    # API 客户端与 App 交互测试
docs/
  SPEC-v3.md / SPEC.md
  screenshots/              # 上面的运行效果图
```

---

## 4. 快速开始

```bash
py -m pip install -r backend/requirements.txt
npm install --prefix frontend

# 首次启动会自动执行 Alembic 迁移；空库会幂等灌入演示数据
py -m uvicorn backend.app.main:app --reload --port 8000
npm run dev --prefix frontend
```

开发模式访问 `http://localhost:5173`，Vite 把 `/api` 代理到 `http://localhost:8000`。

生产模式由 FastAPI 直接托管前端构建产物：

```bash
npm run build --prefix frontend
DATABASE_URL=postgresql+psycopg://user:pass@host:5432/ops JWT_SECRET=<强随机值> OPS_SEED=false \
  py -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

访问 `http://localhost:8000`。

### 4.1 演示账号

| 邮箱 | 密码 | 可访问店铺 | 可扮演身份 |
| --- | --- | --- | --- |
| `ops@example.com` | `Ops@2026!` | 拾光衣橱旗舰店 | 选品 / 商品 / 客服 / 增长 |
| `ops@example.com` | `Ops@2026!` | 拾光衣橱奥莱店 | 商品 / 客服 |
| `content@example.com` | `Ops@2026!` | 拾光衣橱旗舰店 | 内容 / 选品 |

密码可用 `OPS_DEMO_PASSWORD` 修改。演示数据只在空库或显式 `OPS_SEED=true` 时灌入，且只补齐不覆盖。

### 4.2 典型操作路径

1. 登录：前端调用 `POST /api/v1/auth/login`，拿到 access/refresh 与可访问店铺。
2. 选店：写入 `X-Store-Id`；切换店铺后重拉 bootstrap、告警、发布队列与会话。
3. 选身份：写入 `X-Role-Id`；服务端校验该身份是否属于当前店铺的 membership。
4. 执行任务：`POST /api/v1/tasks/execute`，传 `command`、`role_id`、可选 `session_id` 与 `dry_run`。
5. 查看历史：会话运行历史来自 `GET /api/v1/sessions/{id}/runs`，刷新浏览器不会丢失。
6. 追问：后续任务从 `session_context` 读取此前引用的 SKU / 候选 / 告警 ID。

---

## 5. 配置

所有密钥与凭证只从环境变量读取。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///backend/data/apparel_ops.db` | 生产用 Postgres，本地可 SQLite |
| `JWT_SECRET` | 开发占位值 | **生产必填** |
| `ACCESS_TOKEN_TTL_MINUTES` | 30 | access 有效期 |
| `REFRESH_TOKEN_TTL_DAYS` | 7 | refresh 有效期，可吊销 |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | ARQ 与分布式锁 |
| `OPS_SEED` | `false` | 空库自动灌演示数据；true 仅补齐不覆盖 |
| `OPS_DEMO_PASSWORD` | `Ops@2026!` | 演示账号密码 |
| `MEMORY_PRIOR_RUNS_LIMIT` | 5 | 注入的最近运行摘要条数 |
| `ENABLE_WORKER` | `false` | 启用 ARQ cron（否则沿用进程内兼容调度） |
| `ENQUEUE_SYNC` | `false` | `POST /catalog/sync` 入队而非同步执行 |
| `ENABLE_SCHEDULER` | `false` | v2 兼容调度开关 |
| `ALERT_DEDUPE_MINUTES` | 30 | 告警去重窗口 |
| `PUBLISH_POLL_MINUTES` | 5 | 发布状态轮询间隔 |
| `ENABLE_PUBLIC_CRAWL` | `false` | 合规公开页采集默认关闭 |
| `CRAWL_RATE_LIMIT_SECONDS` / `CRAWL_MAX_ITEMS` | 3 / 200 | 采集限速与上限 |
| `CONTENT_REQUIRE_APPROVAL` | `true` | 发布前必须审核 |
| `FEISHU_TEST_MODE` / `XHS_TEST_MODE` | 自动 | 无凭证时自动测试模式 |
| `AUDIT_LOG_ENABLED` / `LOG_JSON` | `true` | 审计与结构化 JSON 日志 |

外部平台凭证：

```bash
export JD_APP_KEY=... ; export JD_APP_SECRET=...
export TAOBAO_APP_KEY=... ; export TAOBAO_APP_SECRET=...
export FEISHU_WEBHOOK=... ; export FEISHU_SECRET=... ; export FEISHU_TEST_MODE=false
export XHS_APP_ID=... ; export XHS_APP_SECRET=... ; export XHS_ACCOUNT_ID=... ; export XHS_TEST_MODE=false
```

ARQ worker（需要 Redis）：

```bash
REDIS_URL=redis://127.0.0.1:6379/0 ENABLE_WORKER=true \
  py -m arq backend.app.jobs.worker.WorkerSettings
```

未配置 Redis 时，队列与锁回退为单进程内存模式，适合本地开发；生产应启用 Redis + 多 worker。

---

## 6. API 表面（v1）

除匿名路由外，业务请求需要：

```http
Authorization: Bearer <access_token>
X-Store-Id: store_sgyc
X-Role-Id: goods        # 可选，必须是该店 membership 中的身份
```

未授权统一返回 `403`，`error_code: CAPABILITY_DENIED`；缺少店铺头返回 `400 STORE_REQUIRED`。

| 方法 | 路径 | 所需能力 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | 匿名 | DB/Redis/适配器状态 |
| POST | `/api/v1/auth/login` | 匿名 | 登录，返回 tokens + stores |
| POST | `/api/v1/auth/refresh` | refresh token | 刷新并轮换 refresh |
| POST | `/api/v1/auth/logout` | refresh token | 吊销 refresh |
| GET | `/api/v1/auth/me` / `/stores` | 登录 | 当前用户 / 可访问店铺 |
| GET | `/api/v1/bootstrap` | 登录+店 | 岗位、KPI、任务、权限摘要 |
| POST | `/api/v1/tasks/execute` | 任务对应能力 | 执行并写 `task_runs` |
| POST | `/api/v1/catalog/sync` | `catalog:sync` | 同步（可入队） |
| GET | `/api/v1/catalog/listings` | `market:read` | 商品列表 |
| GET | `/api/v1/catalog/candidates` | `market:read` 或 `selection:write` | **只读**候选池 |
| POST | `/api/v1/catalog/candidates/rebuild` | `selection:write` | 重算并写候选池 |
| GET | `/api/v1/inventory` | `stock:read` | 库存 |
| POST | `/api/v1/inventory/rules` | `stock:write` | 库存规则 |
| POST | `/api/v1/inventory/check` | `stock:read` | 检查；推送另需 `alert:push` |
| GET | `/api/v1/alerts` | 相关读能力 | 告警列表 |
| POST | `/api/v1/alerts/evaluate-competitors` | `competitor:read` | 竞品评估 |
| POST | `/api/v1/alerts/{id}/push` | `alert:push` | 重推告警 |
| POST | `/api/v1/content/drafts` | `content:write` | 生成草稿 |
| POST | `/api/v1/content/drafts/{id}/approve` | `content:publish` | 审核 |
| POST | `/api/v1/content/publish` | `content:publish` | 提交发布 |
| GET | `/api/v1/content/jobs` / `/{id}` | `content:publish` | 发布队列 / 单条 |
| POST | `/api/v1/content/jobs/poll` | `content:publish` | 手动轮询 |
| GET | `/api/v1/content/platforms` | 登录 | 平台清单 |
| GET | `/api/v1/integrations/feishu/status` | 登录 | 飞书状态 |
| GET/POST | `/api/v1/sessions` `/runs` `/memory-items` | 登录+店 | 会话与记忆 |

v2 `/api/*` 保留为兼容层，内部委托 v3 服务；新客户端应使用 `/api/v1`。

---

## 7. 任务 → 服务映射

| 任务 | 服务 | 真实副作用 |
| --- | --- | --- |
| `market-sync` | `services.catalog.sync_market_data` | 写 `sync_runs` / `market_listings` |
| `selection-candidates` | `build_candidates` / `list_candidates` | 写或读 `selection_candidates` |
| `competitor-watch` | `services.competitor.evaluate_competitors` | 写 `alerts`，按配置推飞书 |
| `inventory-alert` / `size-break-alert` | `services.inventory.check_inventory` | 写 `alerts`，按配置推飞书 |
| `xhs-publish` | `content.create_draft` + `publisher.submit_publish` | 草稿 / 发布任务 |
| `publish-status` | `publisher.list_jobs` / `poll_jobs` | 更新发布任务状态 |

其余任务读取店铺域数据或（过渡期）fixtures，结果中通过 `data_sources` 与 `warnings` 明确标注来源，不会伪装成已写外部系统。`dry_run=true` 时不推送、不发布、不写会产生外部副作用的状态。

---

## 8. 数据模型与流转

核心表（全部带 `store_id`）：

| 分组 | 表 | 用途 |
| --- | --- | --- |
| 身份 | `tenants`、`stores`、`users`、`memberships`、`refresh_tokens` | 租户、店铺、用户、角色与令牌 |
| 选品 | `sync_runs`、`market_listings`、`selection_candidates`、`competitor_snapshots` | 同步记录、商品、候选、竞品快照 |
| 商品 | `inventory_items`、`inventory_rules`、`alerts` | 库存、规则、告警 |
| 内容 | `content_drafts`、`publish_jobs` | 草稿与发布任务 |
| 记忆 | `agent_sessions`、`task_runs`、`session_context`、`memory_items` | 会话、运行历史、工作记忆、长期记忆 |
| 运维 | `integration_events`、`audit_events`、`store_job_configs` | 适配器回执、审计、店铺级调度配置 |

```text
京东/淘宝 → market_listings → selection_candidates
竞品快照 → competitor_snapshots → alerts → 飞书
库存/规则 → inventory_items/rules → alerts → 飞书
商品 → content_drafts → publish_jobs → 小红书 → 状态轮询
任务执行 → task_runs + session_context（可追问）→ memory_items
```

迁移与种子策略：

- Alembic 管理全部 schema，`init_db()` 可重复执行。
- v2 旧库检测到无 `store_id` 时，旧表自动改名为 `v2_*` 归档，再创建新表，不覆盖数据。
- 竞品快照使用 `(store_id, competitor_id, captured_date)` 稳定业务键，不再用时间戳生成无限增长的 ID。

---

## 9. 记忆与可追问

| 层 | 表 | 生命周期 |
| --- | --- | --- |
| 会话 | `agent_sessions` | 用户归档/软删 |
| 运行 | `task_runs` | 长期保留，失败也写 |
| 工作记忆 | `session_context` | 随会话，任务自动更新 |
| 长期记忆 | `memory_items` | 店铺/用户/岗位级，可设过期时间 |

执行时注入：`prior_runs`（最近 5 条摘要）+ `working`（SKU/候选/告警 ID 等）+ `long_term`（结构化偏好/事实）。`prior_runs` 只注入摘要，不注入完整 `result_json`，避免上下文膨胀。

---

## 10. 队列与调度

ARQ job 均带 `store_id`，支持多 worker：

| Job | 触发 | 说明 |
| --- | --- | --- |
| `catalog.hot_sync` | 09:00–23:00 每 2h | 京东热销词 |
| `catalog.routine_sync` | 每 6h | 淘宝常规词 |
| `catalog.daily_snapshot` | 每日 02:00 | 类目快照 |
| `alerts.evaluate_competitors` | 每 4h | 竞品评估 |
| `inventory.check` | 每日多次 | 库存/断码 |
| `content.poll_publish_jobs` | 每 5min | 发布状态轮询 |
| `alerts.push` | 事件入队 | 单条推送，带幂等 key |

幂等机制：

- 分布式锁键 `lock:job:{store_id}:{job_name}`。
- 告警在 30 分钟窗口内按 `store_id + dedupe_key` 去重。
- 推送前检查 `status=pushed && push_status=success`，双 worker 不会重复成功推送。

---

## 11. 可观测与审计

- 中间件生成或透传 `X-Request-Id`，响应头回写；结构化日志记录 `request_id`、`user_id`、`store_id`、`path`、`status`、`duration_ms`。
- `audit_events` 记录 `login`、`assume_role`、`approve`、`publish`、`push`、`rule_change`、`catalog_sync` 等动作。
- `GET /api/v1/health` 返回数据库、Redis、飞书/小红书模式与 JD/淘宝配置状态。
- `GET /api/v1/metrics` 暴露最低指标集：`catalog_sync_total`、`alert_push_total`、`publish_job_total`、`task_execute_duration_ms`、`auth_fail_total` 等。

---

## 12. 测试

```bash
py -m pytest backend/tests -q          # 86 项：认证/授权/多店/记忆/编排/幂等/可观测 + v2 回归
npm test --prefix frontend -- --run    # 10 项：v1 客户端、登录态、会话历史、能力门控
npm run build --prefix frontend
```

后端套件：

| 文件 | 覆盖 |
| --- | --- |
| `test_auth.py` | 登录、错误密码、refresh、吊销、me |
| `test_authz_matrix.py` | 任务 + REST 的有能力/无能力路径 |
| `test_tenancy.py` | 跨店数据/会话隔离、种子幂等 |
| `test_memory.py` | 会话、运行历史（含失败）、context、memory-items |
| `test_task_orchestration.py` | 副作用写库、dry_run、真实 trace、候选只读 |
| `test_jobs_idempotency.py` | 分布式锁与告警推送幂等 |
| `test_observability.py` | request_id、health、metrics、审计 |

前端套件覆盖 API 头与 v1 路径、登录恢复、角色切换与能力门控、服务端历史、真实轨迹展示与权限拒绝。

---

## 13. 故障排查

| 现象 | 排查 |
| --- | --- |
| `400 STORE_REQUIRED` | 请求缺少 `X-Store-Id`；登录后先调用 `/stores` 获取店铺 ID |
| `403 CAPABILITY_DENIED` | 当前 `X-Role-Id` 不具备该能力；切换身份或使用有权限账号 |
| `403 STORE_FORBIDDEN` | membership 中没有该店铺，或 membership 已撤销 |
| 集成状态显示部分面板失败 | 该面板需要额外能力（如发布队列需 `content:publish`），其余面板仍正常 |
| health 中 Redis `unavailable` | 本地开发可忽略；生产需启动 Redis 并设置 `REDIS_URL` |
| 登录页提示密码错误 | 确认使用 `OPS_DEMO_PASSWORD` 对应的演示密码 |
| 端口冲突 | 后端默认 8000、Vite 默认 5173；可用 `--port` 与 `vite --port` 调整 |

---

## 14. 合规说明

- 公开采集遵守 robots.txt 与服务条款，不绕过登录、验证码或风控。
- 不采集用户隐私和登录态数据。
- 测试模式回执明确标注 `test_mode`，不伪装成真实发布或推送。
- `JWT_SECRET`、数据库凭证与平台密钥均通过环境变量注入，不写入代码或种子数据。
- 审计保留 `approve` / `publish` / `push` / `rule_change` 等操作；多店隔离为发布门禁。
