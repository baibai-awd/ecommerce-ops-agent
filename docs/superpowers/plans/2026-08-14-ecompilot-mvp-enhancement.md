# EcomPilot MVP 增强版 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将当前 FastAPI + CSV + 静态前端 Demo 增强为一个可演示的电商经营诊断 Agent MVP，展示数据体检、诊断步骤、结构化建议、业务价值拆解、优先级行动计划和中文经营周报。

**Architecture:** 保留小型单体结构，不引入数据库和强制 LLM 依赖。后端先在 `app/agent.py` 内补齐数据体检、结构化推荐、价值拆解和 Agent 步骤；如果实现时文件明显失控，再做小范围模块拆分。前端继续使用 `app/static/index.html` 原生 HTML/CSS/JS 渲染 `/api/dashboard`。

**Tech Stack:** Python 3.11+、FastAPI、Uvicorn、pytest、原生 HTML/CSS/JavaScript、CSV 示例数据。

## Global Constraints

- 保留现有可运行的 FastAPI 应用和静态仪表盘。
- 基于 CSV 数据分析商品、订单、流量、广告和评价。
- 不增加强制 LLM API 依赖。
- 不引入数据库、认证、计费、多店铺管理或真实平台集成。
- `/api/dashboard` 响应必须包含 `overview`、`data_health`、`agent_steps`、`products`、`recommendations`、`value_breakdown`、`priority_plan`、`report`。
- `/api/health`、`/api/dashboard`、`/api/report` 保持可用。
- 每条主要建议必须包含量化业务价值和计算依据。
- 测试必须在无网络、无 LLM key 的情况下运行。
- 本计划不实现 `POST /api/analyze`，因为规格将上传分析标为“如果实现时间允许”的可选接口；本轮先完成核心诊断 MVP。

---

## File Structure

- Modify `pyproject.toml`: 新增最小项目元数据、运行依赖和测试依赖，保证 `uv run pytest` 与 `uv run uvicorn app.main:app --reload --port 8020` 可复现。
- Modify `app/data_loader.py`: 增加 `REQUIRED_COLUMNS`、`DATASET_NAMES`、`validate_data_bundle(data: DataBundle) -> dict[str, Any]`，提供数据体检结果。
- Modify `app/agent.py`: 扩展 `EcommerceOpsAgent.analyze()` 的返回结构；增加 Agent 步骤、统一建议模型、价值拆解、优先级计划和更强周报。
- Modify `app/main.py`: 保持现有接口，确保 `/api/report` 从增强后的分析结果读取 `report`。
- Modify `app/static/index.html`: 新增 Agent 流程面板、价值拆解、优先级计划展示，并适配新的建议字段。
- Create `tests/test_data_loader.py`: 测试 CSV 数值转换和数据体检。
- Create `tests/test_agent.py`: 测试指标、建议、价值拆解和优先级计划。
- Modify `README.md`: 更新启动、测试、增强能力和 API 响应说明。

---

### Task 1: 测试与依赖基座

**Files:**
- Create: `pyproject.toml`
- Create: `tests/test_data_loader.py`
- Modify: `app/data_loader.py`

**Interfaces:**
- Consumes: 当前 `app.data_loader._coerce_value(key: str, value: str) -> Any`
- Produces: 可运行的 `uv run pytest` 测试基座；后续任务继续向 `tests/` 添加测试。

- [ ] **Step 1: 写失败测试，锁定 CSV 数值转换行为**

Create `tests/test_data_loader.py` with:

```python
from app.data_loader import _coerce_value


def test_coerce_value_converts_integer_like_numeric_fields_to_int():
    assert _coerce_value("stock", "42") == 42
    assert isinstance(_coerce_value("stock", "42"), int)


def test_coerce_value_keeps_decimal_numeric_fields_as_float():
    assert _coerce_value("refund_amount", "12.5") == 12.5
    assert isinstance(_coerce_value("refund_amount", "12.5"), float)


def test_coerce_value_strips_non_numeric_strings():
    assert _coerce_value("product_name", "  智能保温杯  ") == "智能保温杯"
```

- [ ] **Step 2: 添加最小 `pyproject.toml`**

Create `pyproject.toml` with:

```toml
[project]
name = "ecommerce-ops-agent"
version = "0.1.0"
description = "EcomPilot ecommerce operations diagnosis agent demo"
requires-python = ">=3.11"
dependencies = [
  "fastapi>=0.116.0",
  "uvicorn>=0.35.0",
]

[dependency-groups]
dev = [
  "pytest>=8.4.0",
  "httpx>=0.28.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 3: 运行测试确认基座可用**

Run:

```bash
uv run pytest tests/test_data_loader.py -v
```

Expected: `3 passed`。如果因为首次解析依赖需要联网且沙箱阻断，按当前环境权限流程用相同命令请求网络许可。

- [ ] **Step 4: 提交**

```bash
git add pyproject.toml tests/test_data_loader.py app/data_loader.py
git commit -m "test: add project test baseline"
```

---

### Task 2: 数据体检结果

**Files:**
- Modify: `app/data_loader.py`
- Modify: `app/agent.py`
- Modify: `tests/test_data_loader.py`

**Interfaces:**
- Consumes: `DataBundle(products, orders, traffic, ads, reviews)`
- Produces: `validate_data_bundle(data: DataBundle) -> dict[str, Any]`
- Produces: `EcommerceOpsAgent.analyze()["data_health"]`

`data_health` shape:

```python
{
    "status": "completed" | "warning" | "attention",
    "row_counts": {"products": int, "orders": int, "traffic": int, "ads": int, "reviews": int},
    "warnings": list[str],
    "errors": list[str],
}
```

- [ ] **Step 1: 写失败测试，覆盖健康数据集**

Append to `tests/test_data_loader.py`:

```python
from app.data_loader import DataBundle, validate_data_bundle


def test_validate_data_bundle_returns_completed_for_valid_minimal_data():
    data = DataBundle(
        products=[
            {
                "product_id": "P1",
                "product_name": "测试商品",
                "category": "测试",
                "cost_price": 50,
                "sale_price": 100,
                "stock": 20,
                "safety_stock": 10,
                "lead_time_days": 5,
            }
        ],
        orders=[
            {
                "order_id": "O1",
                "product_id": "P1",
                "order_date": "2026-05-01",
                "quantity": 2,
                "revenue": 200,
                "refund_amount": 0,
            }
        ],
        traffic=[
            {
                "product_id": "P1",
                "impressions": 1000,
                "clicks": 100,
                "conversions": 10,
            }
        ],
        ads=[
            {
                "campaign_id": "C1",
                "product_id": "P1",
                "spend": 100,
                "revenue_from_ads": 300,
                "clicks": 50,
                "conversions": 5,
                "status": "running",
            }
        ],
        reviews=[
            {
                "review_id": "R1",
                "product_id": "P1",
                "rating": 5,
                "content": "很好",
                "created_at": "2026-05-01",
            }
        ],
    )

    result = validate_data_bundle(data)

    assert result["status"] == "completed"
    assert result["row_counts"] == {
        "products": 1,
        "orders": 1,
        "traffic": 1,
        "ads": 1,
        "reviews": 1,
    }
    assert result["warnings"] == []
    assert result["errors"] == []
```

- [ ] **Step 2: 写失败测试，覆盖孤儿商品引用和负数**

Append:

```python
def test_validate_data_bundle_reports_unknown_product_references_and_negative_values():
    data = DataBundle(
        products=[
            {
                "product_id": "P1",
                "product_name": "测试商品",
                "category": "测试",
                "cost_price": 50,
                "sale_price": 100,
                "stock": -1,
                "safety_stock": 10,
                "lead_time_days": 5,
            }
        ],
        orders=[
            {
                "order_id": "O1",
                "product_id": "PX",
                "order_date": "2026-05-01",
                "quantity": 2,
                "revenue": 200,
                "refund_amount": 0,
            }
        ],
        traffic=[],
        ads=[],
        reviews=[],
    )

    result = validate_data_bundle(data)

    assert result["status"] == "attention"
    assert "products.csv 字段 stock 出现负数：P1" in result["errors"]
    assert "orders.csv 引用了 products.csv 中不存在的商品：PX" in result["errors"]
```

- [ ] **Step 3: 运行失败测试**

Run:

```bash
uv run pytest tests/test_data_loader.py -v
```

Expected: FAIL with `ImportError` or `NameError` for `validate_data_bundle`.

- [ ] **Step 4: 实现数据体检**

Modify `app/data_loader.py` by adding imports and constants:

```python
REQUIRED_COLUMNS = {
    "products": {
        "product_id",
        "product_name",
        "category",
        "cost_price",
        "sale_price",
        "stock",
        "safety_stock",
        "lead_time_days",
    },
    "orders": {"order_id", "product_id", "order_date", "quantity", "revenue", "refund_amount"},
    "traffic": {"product_id", "impressions", "clicks", "conversions"},
    "ads": {"campaign_id", "product_id", "spend", "revenue_from_ads", "clicks", "conversions", "status"},
    "reviews": {"review_id", "product_id", "rating", "content", "created_at"},
}

DATASET_NAMES = ("products", "orders", "traffic", "ads", "reviews")
```

Add helper functions:

```python
def _missing_columns(rows: list[dict[str, Any]], dataset: str) -> list[str]:
    if not rows:
        return []
    return sorted(REQUIRED_COLUMNS[dataset] - set(rows[0].keys()))


def _unknown_product_ids(rows: list[dict[str, Any]], valid_product_ids: set[str]) -> list[str]:
    return sorted(
        {
            row["product_id"]
            for row in rows
            if row.get("product_id") and row["product_id"] not in valid_product_ids
        }
    )


def _negative_numeric_messages(rows: list[dict[str, Any]], dataset: str) -> list[str]:
    messages: list[str] = []
    for row in rows:
        row_id = row.get("product_id") or row.get("order_id") or row.get("campaign_id") or row.get("review_id") or "unknown"
        for key, value in row.items():
            if key in NUMERIC_FIELDS and isinstance(value, (int, float)) and value < 0:
                messages.append(f"{dataset}.csv 字段 {key} 出现负数：{row_id}")
    return messages
```

Add public function:

```python
def validate_data_bundle(data: DataBundle) -> dict[str, Any]:
    datasets = {
        "products": data.products,
        "orders": data.orders,
        "traffic": data.traffic,
        "ads": data.ads,
        "reviews": data.reviews,
    }
    row_counts = {name: len(rows) for name, rows in datasets.items()}
    warnings: list[str] = []
    errors: list[str] = []

    for name, rows in datasets.items():
        if not rows:
            warnings.append(f"{name}.csv 没有数据行")
        for column in _missing_columns(rows, name):
            errors.append(f"{name}.csv 缺少必需字段：{column}")
        errors.extend(_negative_numeric_messages(rows, name))

    valid_product_ids = {row["product_id"] for row in data.products if row.get("product_id")}
    for name in ("orders", "traffic", "ads", "reviews"):
        for product_id in _unknown_product_ids(datasets[name], valid_product_ids):
            errors.append(f"{name}.csv 引用了 products.csv 中不存在的商品：{product_id}")

    status = "attention" if errors else "warning" if warnings else "completed"
    return {
        "status": status,
        "row_counts": row_counts,
        "warnings": warnings,
        "errors": errors,
    }
```

- [ ] **Step 5: 在 Agent 输出中接入 `data_health`**

Modify `app/agent.py` import:

```python
from app.data_loader import DataBundle, validate_data_bundle
```

Modify `analyze()` start and return:

```python
def analyze(self) -> dict[str, Any]:
    data_health = validate_data_bundle(self.data)
    products = [self._product_metrics(product) for product in self.data.products]
    recommendations = self._recommend(products)
    overview = self._overview(products, recommendations)
    report = self._report(overview, recommendations, products)
    return {
        "overview": overview,
        "data_health": data_health,
        "products": products,
        "recommendations": recommendations,
        "report": report,
    }
```

- [ ] **Step 6: 运行测试**

Run:

```bash
uv run pytest tests/test_data_loader.py -v
```

Expected: PASS.

- [ ] **Step 7: 提交**

```bash
git add app/data_loader.py app/agent.py tests/test_data_loader.py
git commit -m "feat: add data health diagnostics"
```

---

### Task 3: 统一建议模型与业务价值拆解

**Files:**
- Modify: `app/agent.py`
- Create: `tests/test_agent.py`

**Interfaces:**
- Consumes: `EcommerceOpsAgent.analyze()`
- Produces: `recommendations: dict[str, list[dict[str, Any]]]` where every action has `id`、`category`、`priority`、`impact_type`、`estimated_impact`、`calculation`、`evidence`
- Produces: `value_breakdown: list[dict[str, Any]]`

`value_breakdown` shape:

```python
[
    {"label": "避免缺货损失", "value": float, "type": "risk_avoidance"},
    {"label": "广告费节省", "value": float, "type": "saving"},
    {"label": "广告加投利润", "value": float, "type": "profit"},
    {"label": "评价治理利润", "value": float, "type": "profit"},
    {"label": "库存现金释放", "value": float, "type": "cash_release"},
    {"label": "分析时间节省", "value": 115, "type": "time"},
]
```

- [ ] **Step 1: 写失败测试，检查建议字段完整性**

Create `tests/test_agent.py`:

```python
from app.agent import EcommerceOpsAgent
from app.data_loader import load_data


def _dashboard():
    return EcommerceOpsAgent(load_data()).analyze()


def _all_actions(recommendations):
    for group in recommendations.values():
        for action in group:
            yield action


def test_recommendations_use_unified_action_model():
    data = _dashboard()
    actions = list(_all_actions(data["recommendations"]))

    assert actions
    for action in actions:
        assert {"id", "category", "product_id", "product_name"} <= action.keys()
        assert {"priority", "action", "reason"} <= action.keys()
        assert {"impact_type", "estimated_impact", "calculation", "evidence"} <= action.keys()
        assert action["priority"] in {"high", "medium", "low"}
        assert action["estimated_impact"] >= 0
        assert isinstance(action["calculation"], str)
        assert isinstance(action["evidence"], dict)
```

- [ ] **Step 2: 写失败测试，检查价值拆解与 overview 对齐**

Append:

```python
def test_value_breakdown_matches_overview_totals():
    data = _dashboard()
    overview = data["overview"]
    breakdown = {item["label"]: item["value"] for item in data["value_breakdown"]}

    assert breakdown["避免缺货损失"] == overview["stockout_loss_prevented"]
    assert breakdown["广告费节省"] == overview["ad_waste_saving"]
    assert breakdown["广告加投利润"] == overview["ad_scale_profit"]
    assert breakdown["评价治理利润"] == overview["review_profit_recovered"]
    assert breakdown["库存现金释放"] == overview["inventory_cash_release"]
    assert breakdown["分析时间节省"] == overview["time_saved_minutes"]
```

- [ ] **Step 3: 运行失败测试**

Run:

```bash
uv run pytest tests/test_agent.py -v
```

Expected: FAIL because `value_breakdown` is missing and recommendation actions still use mixed fields such as `estimated_profit` and `estimated_saving`.

- [ ] **Step 4: 增加 action 构造工具**

Modify `app/agent.py` by adding helper near `percent()`:

```python
PRIORITY_WEIGHT = {"high": 3, "medium": 2, "low": 1}


def action_impact(action: dict[str, Any]) -> float:
    return action["estimated_impact"]


def make_action(
    *,
    action_id: str,
    category: str,
    product: dict[str, Any],
    priority: str,
    action: str,
    reason: str,
    impact_type: str,
    estimated_impact: float,
    calculation: str,
    evidence: dict[str, Any],
    action_type: str | None = None,
) -> dict[str, Any]:
    result = {
        "id": action_id,
        "category": category,
        "product_id": product["product_id"],
        "product_name": product["product_name"],
        "priority": priority,
        "action": action,
        "reason": reason,
        "impact_type": impact_type,
        "estimated_impact": money(estimated_impact),
        "calculation": calculation,
        "evidence": evidence,
    }
    if action_type:
        result["type"] = action_type
    return result
```

- [ ] **Step 5: 改造补货建议**

Replace each append in `_replenishment_actions()` with:

```python
priority = "high" if item["stock_days"] < 5 else "medium"
actions.append(
    make_action(
        action_id=f"replenishment-{item['product_id']}",
        category="replenishment",
        product=item,
        priority=priority,
        action=f"补货 {shortage} 件",
        reason=f"库存仅覆盖 {item['stock_days']} 天，低于采购提前期加安全销售窗口。",
        impact_type="risk_avoidance",
        estimated_impact=estimated_loss,
        calculation=f"{shortage} 件缺口 * ¥{item['margin_per_unit']} 单件毛利",
        evidence={
            "daily_units": item["daily_units"],
            "stock": item["stock"],
            "stock_days": item["stock_days"],
            "lead_time_days": item["lead_time_days"],
            "target_stock": round(target_stock, 2),
            "shortage": shortage,
        },
    )
)
```

Sort with:

```python
return sorted(actions, key=action_impact, reverse=True)
```

- [ ] **Step 6: 改造降价、广告、评价建议**

In `_markdown_actions()`, use:

```python
actions.append(
    make_action(
        action_id=f"markdown-{item['product_id']}",
        category="markdown",
        product=item,
        priority="medium",
        action="做 10%-15% 阶梯降价或组合促销",
        reason=f"库存可售 {item['stock_days']} 天，转化率只有 {percent(item['traffic']['conversion_rate'])}%。",
        impact_type="cash_release",
        estimated_impact=cash_release,
        calculation=f"{item['stock']} 件库存 * ¥{item['cost_price']} 成本 * 18% 预计释放比例",
        evidence={
            "stock": item["stock"],
            "cost_price": item["cost_price"],
            "stock_days": item["stock_days"],
            "conversion_rate": item["traffic"]["conversion_rate"],
        },
    )
)
```

In `_ad_actions()` low ROI branch, use:

```python
actions.append(
    make_action(
        action_id=f"ads-stop-{item['product_id']}",
        category="ads",
        product=item,
        priority="high",
        action="暂停低 ROI 广告并重写投放人群",
        reason=f"广告 ROI 为 {roi}，低于健康线 1.4。",
        impact_type="saving",
        estimated_impact=saved,
        calculation=f"¥{spend} 当前花费 * 45% 可暂停或重分配比例",
        evidence={"roi": roi, "spend": spend, "healthy_roi": 1.4},
        action_type="stop",
    )
)
```

In `_ad_actions()` high ROI branch, use:

```python
actions.append(
    make_action(
        action_id=f"ads-boost-{item['product_id']}",
        category="ads",
        product=item,
        priority="medium",
        action="提高 20% 预算并保留 ROI 监控",
        reason=f"广告 ROI 为 {roi}，且库存覆盖 {item['stock_days']} 天。",
        impact_type="profit",
        estimated_impact=incremental_profit,
        calculation=f"¥{spend} 当前花费 * 20% 增量预算 * ({roi} - 1) * 35% 贡献毛利率",
        evidence={"roi": roi, "spend": spend, "stock_days": item["stock_days"], "scale_rate": 0.2},
        action_type="boost",
    )
)
```

In `_review_actions()`, use:

```python
actions.append(
    make_action(
        action_id=f"review-fix-{item['product_id']}",
        category="review_fix",
        product=item,
        priority="high" if item["refund_rate"] > 0.1 else "medium",
        action=f"优先处理{issue_text}问题",
        reason=f"评分 {item['reviews']['avg_rating']}，退款率 {percent(item['refund_rate'])}%。",
        impact_type="profit",
        estimated_impact=refund_reduction,
        calculation=f"¥{item['refund_amount']} 当前退款金额 * 25% 保守改善比例",
        evidence={
            "avg_rating": item["reviews"]["avg_rating"],
            "refund_rate": item["refund_rate"],
            "refund_amount": item["refund_amount"],
            "top_issues": top_issues,
        },
    )
)
```

All action lists should sort with `action_impact`.

- [ ] **Step 7: 更新 overview 和新增 value_breakdown**

Modify `_overview()` to sum by `impact_type`:

```python
stockout_loss = sum(row["estimated_impact"] for row in recommendations["replenishment"])
ad_saving = sum(row["estimated_impact"] for row in recommendations["ads"] if row.get("type") == "stop")
ad_profit = sum(row["estimated_impact"] for row in recommendations["ads"] if row.get("type") == "boost")
review_profit = sum(row["estimated_impact"] for row in recommendations["review_fixes"])
cash_release = sum(row["estimated_impact"] for row in recommendations["markdown"])
```

Also include these fields in the `_overview()` return payload:

```python
"ad_scale_profit": money(ad_profit),
"review_profit_recovered": money(review_profit),
```

Add method:

```python
def _value_breakdown(self, overview: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"label": "避免缺货损失", "value": overview["stockout_loss_prevented"], "type": "risk_avoidance"},
        {"label": "广告费节省", "value": overview["ad_waste_saving"], "type": "saving"},
        {"label": "广告加投利润", "value": overview["ad_scale_profit"], "type": "profit"},
        {"label": "评价治理利润", "value": overview["review_profit_recovered"], "type": "profit"},
        {"label": "库存现金释放", "value": overview["inventory_cash_release"], "type": "cash_release"},
        {"label": "分析时间节省", "value": overview["time_saved_minutes"], "type": "time"},
    ]
```

Modify `analyze()`:

```python
value_breakdown = self._value_breakdown(overview)
return {
    "overview": overview,
    "data_health": data_health,
    "products": products,
    "recommendations": recommendations,
    "value_breakdown": value_breakdown,
    "report": report,
}
```

- [ ] **Step 8: 更新报告中读取建议影响金额**

In `_report()`, replace:

```python
value = action.get("estimated_profit", action.get("estimated_saving", action.get("estimated_cash_release", 0)))
```

with:

```python
value = action["estimated_impact"]
```

- [ ] **Step 9: 运行测试**

Run:

```bash
uv run pytest tests/test_agent.py tests/test_data_loader.py -v
```

Expected: PASS.

- [ ] **Step 10: 提交**

```bash
git add app/agent.py tests/test_agent.py
git commit -m "feat: add structured recommendations and value breakdown"
```

---

### Task 4: Agent 步骤和优先级行动计划

**Files:**
- Modify: `app/agent.py`
- Modify: `tests/test_agent.py`

**Interfaces:**
- Consumes: `overview`、`data_health`、`recommendations`
- Produces: `agent_steps: list[dict[str, Any]]`
- Produces: `priority_plan: list[dict[str, Any]]`

`agent_steps` shape:

```python
[
    {"id": "data_health", "label": "数据体检", "status": "completed", "summary": "...", "detail": "..."},
    {"id": "metrics", "label": "经营指标计算", "status": "completed", "summary": "...", "detail": "..."},
]
```

`priority_plan` shape: flattened action list sorted by priority weight, then `estimated_impact` descending.

- [ ] **Step 1: 写失败测试，检查 Agent 步骤**

Append to `tests/test_agent.py`:

```python
def test_agent_steps_show_diagnosis_flow():
    data = _dashboard()
    steps = data["agent_steps"]

    assert [step["id"] for step in steps] == [
        "data_health",
        "metrics",
        "risk_diagnosis",
        "value_estimation",
        "priority_plan",
        "report",
    ]
    assert all(step["status"] in {"completed", "warning", "attention"} for step in steps)
    assert all(step["summary"] for step in steps)
```

- [ ] **Step 2: 写失败测试，检查优先级排序**

Append:

```python
def test_priority_plan_sorts_by_priority_then_impact():
    data = _dashboard()
    plan = data["priority_plan"]
    priority_order = {"high": 3, "medium": 2, "low": 1}

    assert plan
    sort_keys = [(priority_order[item["priority"]], item["estimated_impact"]) for item in plan]
    assert sort_keys == sorted(sort_keys, reverse=True)
```

- [ ] **Step 3: 运行失败测试**

Run:

```bash
uv run pytest tests/test_agent.py -v
```

Expected: FAIL because `agent_steps` and `priority_plan` are missing.

- [ ] **Step 4: 实现优先级计划**

Add methods to `EcommerceOpsAgent`:

```python
def _all_actions(self, recommendations: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [
        action
        for group in ("replenishment", "ads", "review_fixes", "markdown")
        for action in recommendations[group]
    ]


def _priority_plan(self, recommendations: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return sorted(
        self._all_actions(recommendations),
        key=lambda action: (PRIORITY_WEIGHT[action["priority"]], action["estimated_impact"]),
        reverse=True,
    )
```

- [ ] **Step 5: 实现 Agent 步骤**

Add method:

```python
def _agent_steps(
    self,
    data_health: dict[str, Any],
    overview: dict[str, Any],
    recommendations: dict[str, list[dict[str, Any]]],
    priority_plan: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    risk_count = (
        overview["stockout_risk_count"]
        + overview["low_roi_ad_count"]
        + overview["review_risk_count"]
    )
    return [
        {
            "id": "data_health",
            "label": "数据体检",
            "status": data_health["status"],
            "summary": f"检查 5 类数据源，共 {sum(data_health['row_counts'].values())} 行记录。",
            "detail": "；".join(data_health["errors"] or data_health["warnings"] or ["字段和引用关系正常"]),
        },
        {
            "id": "metrics",
            "label": "经营指标计算",
            "status": "completed",
            "summary": f"GMV ¥{overview['gmv']:,}，毛利 ¥{overview['gross_profit']:,}，广告 ROI {overview['ad_roi']}。",
            "detail": f"整体转化率 {percent(overview['conversion_rate'])}，退款率 {percent(overview['refund_rate'])}。",
        },
        {
            "id": "risk_diagnosis",
            "label": "风险识别",
            "status": "attention" if risk_count else "completed",
            "summary": f"识别 {risk_count} 个需要处理的库存、广告或评价风险。",
            "detail": f"缺货 {overview['stockout_risk_count']} 个，低 ROI 广告 {overview['low_roi_ad_count']} 个，评价/退款风险 {overview['review_risk_count']} 个。",
        },
        {
            "id": "value_estimation",
            "label": "价值测算",
            "status": "completed",
            "summary": f"预计利润改善 ¥{overview['projected_profit_lift']:,}，库存现金释放 ¥{overview['inventory_cash_release']:,}。",
            "detail": "每条建议都保留 estimated_impact 和 calculation，便于复核。",
        },
        {
            "id": "priority_plan",
            "label": "行动排序",
            "status": "completed",
            "summary": f"生成 {len(priority_plan)} 条下周优先行动。",
            "detail": "按 high/medium/low 优先级和预计影响金额排序。",
        },
        {
            "id": "report",
            "label": "周报生成",
            "status": "completed",
            "summary": "已生成面向运营人员的自然语言诊断周报。",
            "detail": "周报包含高价值商品、需关注商品和下周行动优先级。",
        },
    ]
```

- [ ] **Step 6: 接入 `analyze()`**

Modify `analyze()`:

```python
priority_plan = self._priority_plan(recommendations)
agent_steps = self._agent_steps(data_health, overview, recommendations, priority_plan)
report = self._report(overview, recommendations, products)
return {
    "overview": overview,
    "data_health": data_health,
    "agent_steps": agent_steps,
    "products": products,
    "recommendations": recommendations,
    "value_breakdown": value_breakdown,
    "priority_plan": priority_plan,
    "report": report,
}
```

- [ ] **Step 7: 运行测试**

Run:

```bash
uv run pytest tests/test_agent.py tests/test_data_loader.py -v
```

Expected: PASS.

- [ ] **Step 8: 提交**

```bash
git add app/agent.py tests/test_agent.py
git commit -m "feat: expose agent steps and priority plan"
```

---

### Task 5: 前端仪表盘增强

**Files:**
- Modify: `app/static/index.html`

**Interfaces:**
- Consumes: `/api/dashboard` fields `agent_steps`、`value_breakdown`、`priority_plan` and unified action model.
- Produces: 页面展示 KPI、Agent 流程、行动计划、商品诊断表、价值拆解、周报。

- [ ] **Step 1: 更新建议影响读取逻辑**

In `app/static/index.html`, replace `impact(item)` with:

```javascript
function impact(item) {
  return item.estimated_impact || 0;
}
```

- [ ] **Step 2: 新增 Agent 流程和价值拆解容器**

In `<main>` after `<section class="kpis" id="kpis"></section>`, add:

```html
<section class="grid">
  <div class="card">
    <div class="section-title">
      <h2>Agent 诊断流程</h2>
      <span class="hint">从数据体检到周报生成</span>
    </div>
    <div class="steps" id="agentSteps"></div>
  </div>

  <div class="card">
    <div class="section-title">
      <h2>业务价值拆解</h2>
      <span class="hint">每项价值均可追溯</span>
    </div>
    <div class="value-list" id="valueBreakdown"></div>
  </div>
</section>
```

- [ ] **Step 3: 新增优先级计划容器**

In the existing action recommendation card, keep `id="recommendations"` but change section title to:

```html
<h2>下周优先行动</h2>
<span class="hint">按优先级和预计影响排序</span>
```

- [ ] **Step 4: 添加样式**

In `<style>`, add:

```css
.steps,
.value-list {
  display: grid;
  gap: 10px;
}

.step,
.value-row {
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 12px;
  background: #fff;
}

.step-top,
.value-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.step-title {
  font-weight: 800;
}

.step-summary,
.step-detail {
  color: var(--muted);
  line-height: 1.5;
  font-size: 13px;
  margin-top: 6px;
}

.tag.completed {
  background: #e8f5ee;
  color: var(--good);
}

.tag.warning {
  background: #fff4df;
  color: var(--accent-2);
}

.tag.attention {
  background: #fdecec;
  color: var(--risk);
}
```

- [ ] **Step 5: 添加渲染函数**

In `<script>`, add:

```javascript
function renderAgentSteps(steps) {
  document.querySelector("#agentSteps").innerHTML = steps
    .map(
      (step) => `<article class="step">
        <div class="step-top">
          <div>
            <div class="step-title">${step.label}</div>
            <div class="step-summary">${step.summary}</div>
          </div>
          <span class="tag ${step.status}">${step.status}</span>
        </div>
        <div class="step-detail">${step.detail}</div>
      </article>`
    )
    .join("");
}

function renderValueBreakdown(items) {
  document.querySelector("#valueBreakdown").innerHTML = items
    .map((item) => {
      const value = item.type === "time" ? `${item.value} 分钟` : money(item.value);
      return `<div class="value-row">
        <div>
          <strong>${item.label}</strong>
          <div class="hint">${item.type}</div>
        </div>
        <div class="money">${value}</div>
      </div>`;
    })
    .join("");
}
```

- [ ] **Step 6: 使用 `priority_plan` 渲染建议**

Replace `renderRecommendations(groups)` with:

```javascript
function renderRecommendations(items) {
  document.querySelector("#recommendations").innerHTML = items
    .slice(0, 8)
    .map(
      (item) => `<article class="rec">
        <div class="rec-head">
          <div>
            <div class="rec-title">${item.product_name}</div>
            <div class="rec-action">${item.action}</div>
          </div>
          <span class="tag ${item.priority}">${item.category}</span>
        </div>
        <div class="rec-reason">${item.reason}</div>
        <div class="rec-reason" style="margin-top: 8px">${item.calculation}</div>
        <div class="money" style="margin-top: 10px">预计影响 ${money(impact(item))}</div>
      </article>`
    )
    .join("");
}
```

- [ ] **Step 7: 更新启动渲染**

Modify `boot()`:

```javascript
renderKpis(data.overview);
renderAgentSteps(data.agent_steps);
renderValueBreakdown(data.value_breakdown);
renderRecommendations(data.priority_plan);
renderProducts(data.products);
renderBars(data.products);
document.querySelector("#report").textContent = data.report;
```

- [ ] **Step 8: 启动本地服务人工检查**

Run:

```bash
uv run uvicorn app.main:app --reload --port 8020
```

Open `http://127.0.0.1:8020` and confirm:

- KPI 区显示 4 个指标。
- Agent 诊断流程显示 6 个步骤。
- 业务价值拆解显示 6 行。
- 下周优先行动显示建议卡片并包含计算依据。
- 商品诊断表和周报仍正常展示。

- [ ] **Step 9: 提交**

```bash
git add app/static/index.html
git commit -m "feat: enhance operations dashboard"
```

---

### Task 6: API、文档和最终验证

**Files:**
- Modify: `README.md`
- Modify: `tests/test_agent.py`

**Interfaces:**
- Consumes: 完整 `/api/dashboard` payload
- Produces: README 与最终 API 结构一致；测试覆盖 `/api/dashboard` 必需顶层字段。

- [ ] **Step 1: 写 API 结构测试**

Append to `tests/test_agent.py`:

```python
def test_dashboard_payload_contains_required_top_level_sections():
    data = _dashboard()

    assert {
        "overview",
        "data_health",
        "agent_steps",
        "products",
        "recommendations",
        "value_breakdown",
        "priority_plan",
        "report",
    } <= data.keys()
```

- [ ] **Step 2: 运行测试**

Run:

```bash
uv run pytest -v
```

Expected: PASS.

- [ ] **Step 3: 更新 README 的能力说明**

Modify `README.md` top section to include:

```markdown
EcomPilot is a runnable demo project for an ecommerce operations diagnosis agent. It analyzes
sales, inventory, traffic, ad spend, and reviews, then produces quantified business
recommendations, an explainable Agent diagnosis flow, a business value breakdown, and a weekly
operations report.
```

Add to API section:

```markdown
`GET /api/dashboard` returns:

- `overview`: GMV, gross profit, refund rate, conversion rate, ad ROI, and projected impact.
- `data_health`: row counts, warnings, and errors from source data checks.
- `agent_steps`: the deterministic diagnosis flow from data checks to report generation.
- `products`: per-product operating metrics.
- `recommendations`: grouped actions for replenishment, markdown, ads, and review fixes.
- `value_breakdown`: quantified value sources.
- `priority_plan`: flattened next-week action list sorted by priority and impact.
- `report`: natural-language weekly operations report.
```

Add testing section:

```markdown
## Test

```bash
uv run pytest -v
```
```

- [ ] **Step 4: 验证 HTTP 接口**

Run server in one terminal:

```bash
uv run uvicorn app.main:app --port 8020
```

Run in another terminal:

```bash
curl -s http://127.0.0.1:8020/api/health
curl -s http://127.0.0.1:8020/api/dashboard
curl -s http://127.0.0.1:8020/api/report
```

Expected:

- `/api/health` includes `"status":"ok"`.
- `/api/dashboard` includes `"agent_steps"` and `"priority_plan"`.
- `/api/report` includes `"report"`.

- [ ] **Step 5: 最终状态检查**

Run:

```bash
git status --short
```

Expected: only README/test changes staged or unstaged from this task before commit.

- [ ] **Step 6: 提交**

```bash
git add README.md tests/test_agent.py
git commit -m "docs: document enhanced dashboard payload"
```

- [ ] **Step 7: 最终全量验证**

Run:

```bash
uv run pytest -v
```

Run:

```bash
uv run uvicorn app.main:app --port 8020
```

Then confirm in browser:

```text
http://127.0.0.1:8020
```

Expected: tests pass, server starts, dashboard renders all enhanced sections.

---

## Self-Review

### Spec Coverage

- 数据体检：Task 2 implements `data_health` and validation tests.
- 经营指标：Existing agent metrics remain; Task 3 and Task 6 add regression coverage around dashboard payload.
- 风险识别：Existing recommendation rules remain; Task 3 converts them to the unified model with evidence and calculations.
- 价值测算：Task 3 adds `value_breakdown` and action-level `estimated_impact`.
- 行动排序：Task 4 adds `priority_plan`.
- 周报输出：Existing `_report()` remains; Task 3 updates it to read unified impact fields.
- 前端体验：Task 5 adds Agent flow, value breakdown, priority plan, and calculation display.
- API：Task 6 verifies required top-level dashboard sections.
- 测试：Tasks 1, 2, 3, 4, and 6 add focused pytest coverage.

### Deliberate Scope Choice

`POST /api/analyze` is not included in this plan because the approved spec marks it as optional if implementation time allows. The core MVP value comes from the deterministic diagnosis flow, structured recommendations, value breakdown, priority plan, report, and tests.

### Placeholder Scan

This plan contains no unresolved placeholder markers or unspecified implementation gaps. Every implementation task lists exact files, interfaces, commands, and concrete code or markup snippets for the intended change.

### Type Consistency

The plan consistently uses:

- `validate_data_bundle(data: DataBundle) -> dict[str, Any]`
- `agent_steps: list[dict[str, Any]]`
- `value_breakdown: list[dict[str, Any]]`
- `priority_plan: list[dict[str, Any]]`
- action field `estimated_impact` for all recommendation categories
