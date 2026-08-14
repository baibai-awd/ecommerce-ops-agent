from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"


@dataclass(frozen=True)
class DataBundle:
    products: list[dict[str, Any]]
    orders: list[dict[str, Any]]
    traffic: list[dict[str, Any]]
    ads: list[dict[str, Any]]
    reviews: list[dict[str, Any]]


NUMERIC_FIELDS = {
    "cost_price",
    "sale_price",
    "stock",
    "safety_stock",
    "lead_time_days",
    "quantity",
    "revenue",
    "refund_amount",
    "impressions",
    "clicks",
    "conversions",
    "spend",
    "revenue_from_ads",
    "rating",
}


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


def _coerce_value(key: str, value: str) -> Any:
    value = value.strip()
    if key in NUMERIC_FIELDS:
        number = float(value)
        return int(number) if number.is_integer() else number
    return value


def read_csv(name: str) -> list[dict[str, Any]]:
    path = DATA_DIR / name
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        return [
            {key: _coerce_value(key, value) for key, value in row.items()}
            for row in reader
        ]


def load_data() -> DataBundle:
    return DataBundle(
        products=read_csv("products.csv"),
        orders=read_csv("orders.csv"),
        traffic=read_csv("traffic.csv"),
        ads=read_csv("ads.csv"),
        reviews=read_csv("reviews.csv"),
    )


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
