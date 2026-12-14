"""服饰店铺示例数据与岗位配置：所有任务结果由此生成。"""

STORE = {
    "name": "拾光衣橱",
    "platform": "天猫 / 淘宝 / 抖音小店",
    "category": "女装 / 轻户外服饰",
    "period": "2026-12-05 ~ 2026-12-11",
    "owner": "服饰运营组",
}

ROLES = [
    {
        "id": "selection",
        "name": "选品运营",
        "glyph": "选",
        "tagline": "采集 · 候选 · 趋势",
        "accent": "#ff6b35",
        "short": "负责京东/淘宝数据采集、选品评分与趋势判断",
        "capabilities": ["京东淘宝数据同步", "选品候选池生成", "服饰趋势报告", "竞品价格监控"],
        "permissions": ["market:read", "catalog:sync", "competitor:read", "selection:write"],
        "denied": ["goods:write", "stock:write", "content:publish", "ticket:write"],
    },
    {
        "id": "goods",
        "name": "商品运营",
        "glyph": "品",
        "tagline": "商品 · 库存 · 活动",
        "accent": "#e8b84b",
        "short": "负责服饰商品生命周期、尺码库存与促销配置",
        "capabilities": ["商品上下架管理", "库存监控与预警", "尺码断码监控", "价格与促销活动配置", "店铺数据概览"],
        "permissions": ["goods:read", "goods:write", "stock:read", "stock:write", "promo:write", "shop:read"],
        "denied": ["content:publish", "ticket:write", "ads:write", "report:export"],
    },
    {
        "id": "content",
        "name": "内容运营",
        "glyph": "文",
        "tagline": "文案 · 主图 · 发布",
        "accent": "#c792ea",
        "short": "负责服饰内容生成、审核与小红书真实发布",
        "capabilities": ["服饰标题与详情页文案", "主图与卖点优化", "内容发布计划", "小红书笔记生成与发布", "发布状态跟踪"],
        "permissions": ["goods:read", "content:write", "calendar:write", "asset:read", "content:publish"],
        "denied": ["goods:write", "stock:write", "promo:write", "ads:write", "ticket:write"],
    },
    {
        "id": "service",
        "name": "客服运营",
        "glyph": "客",
        "tagline": "应答 · 物流 · 售后",
        "accent": "#4fd1a5",
        "short": "处理尺码咨询、退换货、物流售后与差评风险",
        "capabilities": ["常见问题自动应答", "订单与物流查询", "售后工单处理", "差评预警与跟进"],
        "permissions": ["order:read", "ticket:write", "review:read", "faq:write", "coupon:write"],
        "denied": ["goods:write", "promo:write", "ads:write", "content:publish"],
    },
    {
        "id": "growth",
        "name": "数据投放运营",
        "glyph": "增",
        "tagline": "数据 · 漏斗 · ROI",
        "accent": "#6ea8ff",
        "short": "负责经营分析、竞品对比和付费流量效率",
        "capabilities": ["销售与流量数据汇总", "转化漏斗分析", "竞品对比", "周期性经营报告", "广告计划与预算", "ROI 与优化建议"],
        "permissions": ["data:read", "report:write", "competitor:read", "funnel:read", "ads:read", "ads:write", "budget:write"],
        "denied": ["goods:write", "stock:write", "ticket:write", "content:publish"],
    },
]

ROLE_KPIS = {
    "selection": [
        {"label": "本周采集商品", "value": "1,280", "delta": "+18.6%", "tone": "up"},
        {"label": "候选款", "value": "36", "delta": "8 款待评估", "tone": "warn"},
        {"label": "竞品监控", "value": "24 款", "delta": "3 款降价", "tone": "warn"},
        {"label": "趋势命中率", "value": "72.4%", "delta": "+4.1%", "tone": "up"},
    ],
    "goods": [
        {"label": "在售 SKU", "value": "6", "delta": "2 需补货", "tone": "warn"},
        {"label": "库存周转", "value": "16.8 天", "delta": "-2.4 天", "tone": "up"},
        {"label": "断码风险款", "value": "3", "delta": "需今日处理", "tone": "warn"},
        {"label": "动销率", "value": "81.7%", "delta": "+6.2%", "tone": "up"},
    ],
    "content": [
        {"label": "本月笔记", "value": "18 篇", "delta": "+5 篇", "tone": "up"},
        {"label": "待发布", "value": "4 篇", "delta": "2 篇待审核", "tone": "warn"},
        {"label": "小红书曝光", "value": "21.6 万", "delta": "+24.7%", "tone": "up"},
        {"label": "笔记互动率", "value": "4.8%", "delta": "+0.7pp", "tone": "up"},
    ],
    "service": [
        {"label": "平均响应", "value": "38 秒", "delta": "-6 秒", "tone": "up"},
        {"label": "尺码咨询占比", "value": "42%", "delta": "+5pp", "tone": "warn"},
        {"label": "退换货工单", "value": "11", "delta": "3 加急", "tone": "warn"},
        {"label": "满意度", "value": "96.8%", "delta": "+0.6%", "tone": "up"},
    ],
    "growth": [
        {"label": "全店 GMV", "value": "¥512,480", "delta": "+14.2%", "tone": "up"},
        {"label": "支付转化率", "value": "3.46%", "delta": "+0.28pp", "tone": "up"},
        {"label": "广告 ROAS", "value": "5.18", "delta": "+0.36", "tone": "up"},
        {"label": "客单价", "value": "¥268", "delta": "+¥12", "tone": "up"},
    ],
}

PRODUCTS = [
    {"sku": "F1001", "spu": "FU-W001", "name": "轻量防风连帽外套", "color": "燕麦白", "size": "M", "price": 329, "cost": 138, "stock": 86, "reserved": 12, "incoming": 60, "safety_stock": 40, "sales_7d": 126, "sales_30d": 486, "rating": 4.8, "reviews": 932, "status": "在售", "category": "外套", "material": "聚酯纤维混纺", "season": "秋冬", "age_days": 12},
    {"sku": "F1002", "spu": "FU-W001", "name": "轻量防风连帽外套", "color": "燕麦白", "size": "L", "price": 329, "cost": 138, "stock": 18, "reserved": 8, "incoming": 0, "safety_stock": 40, "sales_7d": 98, "sales_30d": 372, "rating": 4.8, "reviews": 932, "status": "在售", "category": "外套", "material": "聚酯纤维混纺", "season": "秋冬", "age_days": 12},
    {"sku": "F1003", "spu": "FU-T014", "name": "羊毛混纺直筒阔腿裤", "color": "深灰", "size": "S", "price": 269, "cost": 108, "stock": 12, "reserved": 4, "incoming": 80, "safety_stock": 35, "sales_7d": 84, "sales_30d": 318, "rating": 4.7, "reviews": 624, "status": "在售", "category": "裤装", "material": "羊毛混纺", "season": "秋冬", "age_days": 18},
    {"sku": "F1004", "spu": "FU-T014", "name": "羊毛混纺直筒阔腿裤", "color": "深灰", "size": "M", "price": 269, "cost": 108, "stock": 146, "reserved": 10, "incoming": 0, "safety_stock": 35, "sales_7d": 62, "sales_30d": 244, "rating": 4.7, "reviews": 624, "status": "在售", "category": "裤装", "material": "羊毛混纺", "season": "秋冬", "age_days": 18},
    {"sku": "F1005", "spu": "FU-D022", "name": "复古格纹半身裙", "color": "棕色格纹", "size": "M", "price": 199, "cost": 76, "stock": 310, "reserved": 6, "incoming": 0, "safety_stock": 30, "sales_7d": 22, "sales_30d": 96, "rating": 4.5, "reviews": 287, "status": "在售", "category": "裙装", "material": "涤纶", "season": "秋冬", "age_days": 46},
    {"sku": "F1006", "spu": "FU-K009", "name": "轻量抓绒拉链卫衣", "color": "雾蓝", "size": "L", "price": 239, "cost": 94, "stock": 0, "reserved": 0, "incoming": 120, "safety_stock": 45, "sales_7d": 78, "sales_30d": 292, "rating": 4.6, "reviews": 512, "status": "缺货下架", "category": "卫衣", "material": "抓绒", "season": "秋冬", "age_days": 9},
]

MARKET_SEEDS = [
    {"platform": "京东", "item_id": "JD100234", "title": "轻薄防风连帽外套女 秋冬通勤夹克", "price": 299, "list_price": 399, "sales_text": "2.3万+", "sales_est": 23000, "rating": 4.7, "reviews": 1820, "shop": "栖风官方旗舰店", "brand": "栖风", "category": "外套", "color": "米白", "size": "S-XXL", "material": "聚酯纤维", "season": "秋冬", "url": "https://item.jd.com/100234.html", "data_source": "seed", "confidence": 0.62},
    {"platform": "淘宝", "item_id": "TB880912", "title": "羊毛混纺阔腿裤女 高腰垂感直筒裤", "price": 239, "list_price": 329, "sales_text": "月销8000+", "sales_est": 8000, "rating": 4.8, "reviews": 3260, "shop": "初白女装", "brand": "初白", "category": "裤装", "color": "深灰/黑", "size": "S-XL", "material": "羊毛混纺", "season": "秋冬", "url": "https://item.taobao.com/880912", "data_source": "seed", "confidence": 0.66},
    {"platform": "京东", "item_id": "JD100877", "title": "抓绒卫衣女 复古宽松拉链外套", "price": 219, "list_price": 289, "sales_text": "1.1万+", "sales_est": 11000, "rating": 4.6, "reviews": 1460, "shop": "暖序服饰", "brand": "暖序", "category": "卫衣", "color": "雾蓝/米色", "size": "S-XL", "material": "抓绒", "season": "秋冬", "url": "https://item.jd.com/100877.html", "data_source": "seed", "confidence": 0.6},
    {"platform": "淘宝", "item_id": "TB881204", "title": "格纹半身裙女 秋冬复古A字裙", "price": 169, "list_price": 259, "sales_text": "月销4200+", "sales_est": 4200, "rating": 4.5, "reviews": 980, "shop": "木棉日记", "brand": "木棉日记", "category": "裙装", "color": "棕格", "size": "S-L", "material": "涤纶", "season": "秋冬", "url": "https://item.taobao.com/881204", "data_source": "seed", "confidence": 0.58},
]

COMPETITORS = [
    {"id": "CP01", "brand": "栖风", "product": "轻量防风连帽外套", "platform": "京东", "our_sku": "F1001", "price": 299, "price_prev": 349, "sales_7d": 1850, "sales_prev": 1320, "rating": 4.7, "url": "https://item.jd.com/100234.html", "advantage": "价格低 ¥30，评价基数大", "weakness": "尺码不全"},
    {"id": "CP02", "brand": "初白", "product": "羊毛混纺阔腿裤", "platform": "淘宝", "our_sku": "F1003", "price": 239, "price_prev": 239, "sales_7d": 1360, "sales_prev": 980, "rating": 4.8, "url": "https://item.taobao.com/880912", "advantage": "内容种草强，搭配笔记多", "weakness": "发货周期 3 天"},
    {"id": "CP03", "brand": "暖序", "product": "抓绒拉链卫衣", "platform": "京东", "our_sku": "F1006", "price": 219, "price_prev": 259, "sales_7d": 960, "sales_prev": 870, "rating": 4.6, "url": "https://item.jd.com/100877.html", "advantage": "价格优势明显", "weakness": "色差评价集中"},
]

TRAFFIC = [
    {"channel": "搜索", "visitors": 38200, "orders": 1428, "gmv": 384240, "cr": 3.7, "change": "+9.2%"},
    {"channel": "推荐", "visitors": 24600, "orders": 612, "gmv": 164680, "cr": 2.5, "change": "+16.8%"},
    {"channel": "小红书", "visitors": 13800, "orders": 642, "gmv": 172760, "cr": 4.7, "change": "+31.4%"},
    {"channel": "直通车", "visitors": 9800, "orders": 382, "gmv": 102720, "cr": 3.9, "change": "+4.6%"},
    {"channel": "私域", "visitors": 5200, "orders": 312, "gmv": 86080, "cr": 6.0, "change": "+2.8%"},
]

FUNNEL = [
    {"stage": "曝光", "count": 528000, "rate": "100%"},
    {"stage": "点击", "count": 91600, "rate": "17.3%"},
    {"stage": "加购", "count": 15824, "rate": "17.3%"},
    {"stage": "下单", "count": 4016, "rate": "25.4%"},
    {"stage": "支付", "count": 3376, "rate": "84.1%"},
]

CAMPAIGNS = [
    {"id": "AD-001", "name": "直通车-防风外套-核心词", "channel": "直通车", "budget": 900, "spend": 712, "orders": 42, "gmv": 13818, "ctr": 4.6, "cpc": 1.72, "status": "投放中"},
    {"id": "AD-002", "name": "引力魔方-阔腿裤-人群", "channel": "引力魔方", "budget": 650, "spend": 628, "orders": 28, "gmv": 7532, "ctr": 3.4, "cpc": 2.12, "status": "预算临界"},
    {"id": "AD-003", "name": "万相台-全店拉新", "channel": "万相台", "budget": 500, "spend": 438, "orders": 11, "gmv": 2948, "ctr": 2.1, "cpc": 2.94, "status": "低效"},
    {"id": "AD-004", "name": "小红书-卫衣-达人种草", "channel": "小红书", "budget": 600, "spend": 486, "orders": 34, "gmv": 8126, "ctr": 5.8, "cpc": 1.24, "status": "优质"},
]

ORDERS = [
    {"id": "O20261210001", "customer": "林女士", "sku": "F1002", "name": "轻量防风连帽外套 L", "status": "运输中", "carrier": "中通", "tracking": "ZT582947193026", "eta": "2026-12-12", "issue": "无"},
    {"id": "O20261209027", "customer": "陈先生", "sku": "F1003", "name": "羊毛阔腿裤 S", "status": "已签收", "carrier": "顺丰", "tracking": "SF139284756301", "eta": "2026-12-10", "issue": "无"},
    {"id": "O20261208042", "customer": "王女士", "sku": "F1005", "name": "格纹半身裙 M", "status": "售后中", "carrier": "圆通", "tracking": "YT720193845612", "eta": "2026-12-09", "issue": "色差 / 尺码偏大"},
    {"id": "O20261207018", "customer": "赵先生", "sku": "F1001", "name": "轻量防风连帽外套 M", "status": "运输中", "carrier": "京东", "tracking": "JD983745120936", "eta": "2026-12-12", "issue": "无"},
]

REVIEWS = [
    {"id": "R-301", "customer": "陈**", "sku": "F1003", "rating": 2, "text": "尺码偏小，换货流程太久，客服回复慢。", "order": "O20261209027", "risk": "高", "tag": "尺码 + 响应"},
    {"id": "R-302", "customer": "周**", "sku": "F1005", "rating": 2, "text": "颜色和图片差很多，料子也比想象中薄。", "order": "O20261208042", "risk": "高", "tag": "描述不符"},
    {"id": "R-303", "customer": "孙**", "sku": "F1001", "rating": 3, "text": "防风效果不错，但袖子略长。", "order": "O20261210001", "risk": "中", "tag": "版型预期"},
]

FAQS = [
    {"question": "尺码怎么选？", "answer": "亲亲，建议按平时穿着尺码选择；若介于两个尺码之间，外套建议选大一码。可把身高体重发我，我帮您确认。", "source": "FAQ-SIZE-01"},
    {"question": "可以退换货吗？", "answer": "支持 7 天无理由退换，吊牌与包装需保持完好。您提供订单号后我为您生成售后单。", "source": "FAQ-RT-02"},
    {"question": "多久发货？", "answer": "现货商品 48 小时内发出，预售商品以详情页标注时间为准。节假日顺延 1 个工作日。", "source": "FAQ-SH-03"},
    {"question": "怎么查物流？", "answer": "亲亲，您可以在订单详情页查看实时物流；也可以把订单号发给我，我帮您查询最新进度。", "source": "FAQ-LG-04"},
]

CONTENT_PLAN = [
    {"day": "周一", "channel": "小红书", "topic": "通勤防风外套三种搭配", "goal": "搜索卡位", "asset": "图文 9 图 + 长文案", "owner": "内容组", "status": "待拍摄"},
    {"day": "周二", "channel": "小红书", "topic": "小个子阔腿裤显高公式", "goal": "种草引流", "asset": "对比图 6 图", "owner": "内容组", "status": "撰写中"},
    {"day": "周三", "channel": "小红书", "topic": "秋冬抓绒卫衣实测", "goal": "详情页导流", "asset": "实测视频 + 细节图", "owner": "内容组", "status": "待剪辑"},
    {"day": "周四", "channel": "小红书", "topic": "格纹半身裙复古穿搭", "goal": "节日转化", "asset": "穿搭图 8 图", "owner": "内容组", "status": "待制作"},
]

PUBLISH_PLATFORMS = [
    {"id": "xiaohongshu", "name": "小红书", "enabled": True, "note": "首期真实发布平台"},
    {"id": "douyin", "name": "抖音", "enabled": False, "note": "接口预留"},
    {"id": "wechat_channels", "name": "视频号", "enabled": False, "note": "接口预留"},
    {"id": "taobao_guide", "name": "淘宝逛逛", "enabled": False, "note": "接口预留"},
]
