import pytest

from app.data_loader import DataBundle, _coerce_value, load_data, validate_data_bundle
from app.agent import EcommerceOpsAgent


def test_coerce_value_converts_integer_like_numeric_fields_to_int():
    assert _coerce_value("stock", "42") == 42
    assert isinstance(_coerce_value("stock", "42"), int)


def test_coerce_value_keeps_decimal_numeric_fields_as_float():
    assert _coerce_value("refund_amount", "12.5") == 12.5
    assert isinstance(_coerce_value("refund_amount", "12.5"), float)


def test_coerce_value_strips_non_numeric_strings():
    assert _coerce_value("product_name", "  智能保温杯  ") == "智能保温杯"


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


def test_agent_returns_data_health_when_product_is_missing_required_field():
    data = DataBundle(
        products=[
            {
                "product_name": "测试商品",
                "category": "测试",
                "cost_price": 50,
                "sale_price": 100,
                "stock": 20,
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

    assert result["data_health"]["status"] == "attention"
    assert "products.csv 缺少必需字段：product_id" in result["data_health"]["errors"]
    assert [step["status"] for step in result["agent_steps"][1:]] == ["skipped"] * 5
    assert result["overview"]["time_saved_minutes"] == 0
    assert result["priority_plan"] == []
    assert result["report"].startswith("电商经营诊断 Agent 周报\n\n分析未完成")


def test_load_data_turns_missing_files_into_data_health_errors(tmp_path):
    data = load_data(tmp_path)

    result = validate_data_bundle(data)

    assert result["status"] == "attention"
    assert result["row_counts"] == {
        "products": 0,
        "orders": 0,
        "traffic": 0,
        "ads": 0,
        "reviews": 0,
    }
    assert "products.csv 加载失败：文件不存在" in result["errors"]
    assert "reviews.csv 加载失败：文件不存在" in result["errors"]


@pytest.mark.parametrize(
    ("stock_value", "expected_detail"),
    [
        ("", "字段 stock 为空"),
        ("not-a-number", "字段 stock 不是有效数字"),
        ("NaN", "字段 stock 不是有效数字"),
    ],
)
def test_load_data_turns_invalid_numeric_cells_into_data_health_errors(
    tmp_path, stock_value, expected_detail
):
    (tmp_path / "products.csv").write_text(
        "product_id,product_name,category,cost_price,sale_price,stock,safety_stock,lead_time_days\n"
        f"P1,测试商品,测试,50,100,{stock_value},10,5\n",
        encoding="utf-8",
    )

    data = load_data(tmp_path)
    result = validate_data_bundle(data)

    assert result["status"] == "attention"
    assert any(
        error.startswith("products.csv 加载失败：第 2 行") and expected_detail in error
        for error in result["errors"]
    )
