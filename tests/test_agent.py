from app.agent import EcommerceOpsAgent
from app.data_loader import DataBundle, load_data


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


def test_priority_plan_sorts_by_priority_then_impact():
    data = _dashboard()
    plan = data["priority_plan"]
    priority_order = {"high": 3, "medium": 2, "low": 1}

    assert plan
    sort_keys = [(priority_order[item["priority"]], item["estimated_impact"]) for item in plan]
    assert sort_keys == sorted(sort_keys, reverse=True)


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


def test_missing_product_associations_warn_without_creating_false_actions():
    data = DataBundle(
        products=[
            {
                "product_id": "P1",
                "product_name": "测试商品",
                "category": "测试",
                "cost_price": 50,
                "sale_price": 100,
                "stock": 100,
                "safety_stock": 10,
                "lead_time_days": 5,
            }
        ],
        orders=[],
        traffic=[],
        ads=[],
        reviews=[],
    )

    result = EcommerceOpsAgent(data).analyze()

    assert result["data_health"]["status"] == "warning"
    for dataset in ("orders", "traffic", "ads", "reviews"):
        assert any(dataset in warning and "P1" in warning for warning in result["data_health"]["warnings"])
    assert result["products"][0]["data_presence"] == {
        "orders": False,
        "traffic": False,
        "ads": False,
        "reviews": False,
    }
    assert all(not actions for actions in result["recommendations"].values())
    assert result["priority_plan"] == []


def test_weekly_report_actions_follow_priority_plan_order():
    data = _dashboard()
    action_lines = data["report"].split("下周行动优先级：\n", 1)[1].splitlines()
    expected_lines = [
        f"- {action['product_name']}：{action['action']}，预计影响 ¥{action['estimated_impact']:,}。"
        for action in data["priority_plan"][:8]
    ]

    assert action_lines == expected_lines


def test_action_formulas_and_overview_totals_align_with_evidence():
    data = _dashboard()
    products = {item["product_id"]: item for item in data["products"]}
    recommendations = data["recommendations"]

    for action in recommendations["replenishment"]:
        expected = action["evidence"]["shortage"] * products[action["product_id"]]["margin_per_unit"]
        assert action["estimated_impact"] == round(expected, 2)
    for action in recommendations["markdown"]:
        evidence = action["evidence"]
        assert action["estimated_impact"] == round(evidence["stock"] * evidence["cost_price"] * 0.18, 2)
    for action in recommendations["ads"]:
        evidence = action["evidence"]
        if action["type"] == "stop":
            expected = evidence["spend"] * 0.45
        else:
            expected = evidence["spend"] * evidence["scale_rate"] * (evidence["roi"] - 1) * 0.35
        assert action["estimated_impact"] == round(expected, 2)
    for action in recommendations["review_fixes"]:
        assert action["estimated_impact"] == round(action["evidence"]["refund_amount"] * 0.25, 2)

    overview = data["overview"]
    assert overview["stockout_loss_prevented"] == sum(
        action["estimated_impact"] for action in recommendations["replenishment"]
    )
    assert overview["inventory_cash_release"] == sum(
        action["estimated_impact"] for action in recommendations["markdown"]
    )
    assert overview["projected_profit_lift"] == round(
        overview["stockout_loss_prevented"]
        + overview["ad_waste_saving"]
        + overview["ad_scale_profit"]
        + overview["review_profit_recovered"],
        2,
    )
