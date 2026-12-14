# 服饰店铺运营管理系统 Spec

版本：v2.0  
状态：已实现（当前代码基线）  
适用范围：当前项目原地扩展（FastAPI + Vue 3）

> **演进目标**：生产向多店、登录鉴权、Agent 记忆、任务统一编排与队列等，见 [`docs/SPEC-v3.md`](SPEC-v3.md)。实现以 v3 为准；本文档保留为 v2 已交付行为说明。

## 1. Context

当前项目原为家居场景的运营 Agent 演示。用户要求在原项目上改造为面向服饰类店铺的运营管理系统，重点补齐三项真实能力：京东/淘宝选品数据、竞品/库存告警飞书推送、小红书真实内容发布。

本次改造保留既有前后端分离架构、任务引擎、权限模型和结果展示，不另建项目。系统默认在“无外部凭证”环境运行：采集使用种子数据，推送和发布返回明确标注的测试回执；配置凭证后切换到真实适配器。

## 2. 功能范围

### 2.1 岗位与任务

| role_id | 岗位 | 任务数 | 主要能力 |
| --- | --- | ---: | --- |
| `selection` | 选品运营 | 4 | 京东淘宝数据同步、选品候选池、服饰趋势、竞品价格监控 |
| `goods` | 商品运营 | 5 | 商品上下架、库存预警、尺码断码、促销配置、店铺概览 |
| `content` | 内容运营 | 5 | 服饰文案、主图卖点、内容排期、小红书发布、发布状态 |
| `service` | 客服运营 | 4 | FAQ、订单物流、售后工单、差评预警 |
| `growth` | 数据投放运营 | 6 | 销售流量、漏斗、竞品对比、经营报告、广告预算、ROI |

合计 5 个岗位、24 项任务。任务注册仍由 `backend/app/tasks/*` 中的 `TaskDefinition` 完成，权限校验仍由 `backend/app/task_engine.py` 执行。

### 2.2 本次新增能力

1. 京东/淘宝数据采集：官方 API 优先，合规公开页面采集兜底，种子数据保底。
2. 选品评分：基于销量、评分、折扣、类目匹配度生成候选池。
3. 竞品分析：价格差、销量增速、评分优势触发告警。
4. 飞书推送：告警通过机器人 webhook 推送，支持测试模式、签名、重试和去重。
5. 库存监控：按 SKU/尺码/颜色计算可售天数、断码率、积压风险，并推送飞书。
6. 小红书发布：生成草稿、合规检查、人工审核、发布任务、状态轮询、失败重试。
7. 前端集成面板：展示同步状态、告警队列、发布队列。

## 3. 系统架构与数据流转

```text
Vue 3 SPA (frontend/src)
  -> REST API (backend/app/main.py)
  -> 任务引擎 (task_engine.py)
  -> 业务服务 (services/*)
  -> 外部适配器 (integrations/*)
  -> 京东 / 淘宝 / 飞书 / 小红书
  -> SQLite (backend/data/apparel_ops.db)
```

数据流：

1. `services/catalog.py` 按平台采集数据，写入 `sync_runs`、`market_listings`。
2. `build_candidates()` 计算选品评分，写入 `selection_candidates`。
3. `services/competitor.py` 读取 `competitor_snapshots`，与我方商品比较，调用 `services/alert.py` 生成告警。
4. `services/inventory.py` 读取 `inventory_items` 与 `inventory_rules`，生成库存/断码告警。
5. `alert.py` 对告警按 `dedupe_key` 和 30 分钟窗口去重，调用 `integrations/feishu.py` 推送。
6. `services/content.py` 生成 `content_drafts`；`services/publisher.py` 审核后创建 `publish_jobs`，调用 `integrations/xiaohongshu.py` 发布并轮询状态。
7. 前端通过新增 API 拉取同步状态、告警和发布队列，并复用统一 `TaskResult` 展示任务结果。

## 4. 选品数据爬取

### 4.1 接入方式

优先级：`JDAdapter` / `TaobaoAdapter` 官方开放平台 API → `PublicCollector` 合规公开页面采集 → `MARKET_SEEDS` 种子数据。

- 官方 API 凭证从环境变量读取：`JD_APP_KEY/JD_APP_SECRET`、`TAOBAO_APP_KEY/TAOBAO_APP_SECRET`。
- 公开采集默认关闭，需 `ENABLE_PUBLIC_CRAWL=true`。
- 公开采集遵守 robots.txt；命中禁止规则直接跳过。
- 不采集登录态、用户隐私、验证码绕过或非公开接口数据。
- 单域名默认 1 请求/3 秒，单次最多 200 条，失败退避。

### 4.2 字段范围

| 分类 | 字段 |
| --- | --- |
| 基础 | platform、item_id、title、url、shop、brand、category |
| 价格 | price、list_price |
| 热度 | sales_est、sales_text、rating、reviews |
| 服饰属性 | color、size、material、season |
| 元数据 | data_source（official/public/seed）、confidence、captured_at |

### 4.3 更新频率

| 场景 | 频率 |
| --- | --- |
| 热销词/重点竞品 | 每 2 小时，09:00–23:00 |
| 常规候选词 | 每 6 小时 |
| 全量类目快照 | 每日 02:00 |
| 发布状态轮询 | 每 5 分钟 |
| 告警去重窗口 | 30 分钟 |

周期调度在 `services/scheduler.py`，由 `ENABLE_SCHEDULER=true` 开启；单进程内异步任务实现，适合单实例部署。

## 5. 竞品分析与库存预警

### 5.1 触发条件

竞品告警：
- 竞品价格比我方低 ≥5%：预警；≥10%：紧急。
- 竞品 7 日销量环比 ≥30%：机会。
- 竞品评分 ≥4.8 且价格低于我方：机会。
- 同一 `competitor_id + 规则` 30 分钟内不重复推送。

库存告警：
- 可售天数 <3：紧急；<7：预警。
- 尺码断码率 >30%：预警。
- 可用库存 = stock − reserved < 安全库存：预警。
- 库龄 >30 天且可售 >30 天：积压提示。
- 大促可用 `promotion_factor=1.3` 放大日销估算。

### 5.2 飞书推送格式

机器人 interactive card：

- 标题：`【服饰竞品预警】款式 · 等级` 或 `【库存预警】款式 · 等级`
- 颜色：紧急 red、预警 orange、机会 green、提示 blue
- 字段：SKU、款式、规格、我方价格、竞品价格、价差、销量变化、评分、可用库存、安全库存、可售天数、断码率、在途库存、建议动作。
- 尾部：去重 Key、创建时间、任务入口。
- 无凭证时 `FEISHU_TEST_MODE=true`，返回 `test_mode=true` 的标准卡片回执，不真实外发。

## 6. 内容发布（小红书）

### 6.1 平台清单

| 平台 | 状态 |
| --- | --- |
| 小红书 | 已启用（首期） |
| 抖音 / 视频号 / 淘宝逛逛 | 接口预留，未实现真实发布 |

### 6.2 发布流程

1. `POST /api/content/drafts` 生成草稿。
2. `check_compliance()` 检查极限词、医疗/功效宣称、虚假价格。
3. 默认 `CONTENT_REQUIRE_APPROVAL=true`，草稿进入 `pending_review`。
4. `POST /api/content/drafts/{id}/approve` 人工审核。
5. `POST /api/content/publish` 创建发布任务。
6. `XiaohongshuAdapter.publish_note()` 上传图片、创建笔记、提交审核。
7. `poll_jobs()` 每 5 分钟轮询状态，更新 `published/failed`。
8. 失败最多重试 2 次；成功返回笔记 ID 与链接。

无凭证时 `XHS_TEST_MODE=true`，适配器返回 `XHS-TEST-*` 回执并标注“测试回执：未真实发布”。配置了 `XHS_APP_ID/XHS_APP_SECRET/XHS_ACCOUNT_ID` 且关闭测试模式后走真实 API。

## 7. 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/bootstrap` | 岗位、KPI、任务、权限、店铺 |
| POST | `/api/tasks/execute` | 执行统一任务 |
| POST | `/api/catalog/sync` | 触发选品数据同步 |
| GET | `/api/catalog/listings` | 查询采集商品 |
| GET | `/api/catalog/candidates` | 查询选品候选池 |
| GET | `/api/alerts` | 查询告警 |
| POST | `/api/alerts/evaluate-competitors` | 评估竞品并生成告警 |
| POST | `/api/alerts/{id}/push` | 重推告警 |
| GET | `/api/inventory` | 查询服饰库存 |
| POST | `/api/inventory/rules` | 配置安全库存阈值 |
| POST | `/api/inventory/check` | 手动库存检查 |
| POST | `/api/content/drafts` | 生成内容草稿 |
| POST | `/api/content/drafts/{id}/approve` | 审核草稿 |
| POST | `/api/content/publish` | 提交发布任务 |
| GET | `/api/content/jobs/{id}` | 查询发布状态 |
| GET | `/api/content/platforms` | 平台清单 |
| GET | `/api/integrations/feishu/status` | 飞书配置状态 |

## 8. 数据模型

SQLite 表：`sync_runs`、`market_listings`、`selection_candidates`、`competitor_snapshots`、`inventory_items`、`inventory_rules`、`alerts`、`content_drafts`、`publish_jobs`、`integration_events`。

服饰商品关键字段：sku、spu、name、color、size、stock、reserved、incoming、safety_stock、sales_7d、sales_30d、price、cost、rating、reviews、material、season、age_days、status。

任务结果仍复用 Pydantic `TaskResult`：`title/subtitle/verdict/metrics/sections/warnings/actions/trace/confidence`。

## 9. 非功能与合规

- 凭证只从环境变量读取，不写入代码或前端。
- 公开采集遵守 robots.txt 与服务条款，不绕过登录、验证码或风控。
- 错误响应不暴露堆栈。
- 前端只消费 API 数据，不在前端硬编码权限判断。
- 无凭证时所有外部集成必须明确标注测试模式。
- 支持响应式布局与键盘执行任务。

## 10. 测试与验收

```bash
py -m pytest backend/tests -q
npm test --prefix frontend -- --run
npm run build --prefix frontend
```

验收点：
1. 后端 61+ 测试通过，覆盖 5 岗位、24 任务、采集、告警、库存、发布。
2. 前端测试通过，覆盖 API 客户端、角色切换、任务执行、集成面板、权限拦截。
3. 构建成功，FastAPI 生产模式可同时提供页面和 API。
4. 浏览器联调：切换岗位、运行任务、查看告警、查看发布队列。
5. 未配置凭证时不发起真实外部请求，测试回执明确标注。
