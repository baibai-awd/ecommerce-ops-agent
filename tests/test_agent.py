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
