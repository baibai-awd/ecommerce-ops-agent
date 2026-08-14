from __future__ import annotations

import csv
from dataclasses import dataclass
from math import isfinite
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
    load_errors: tuple[str, ...] = ()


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


class DataLoadError(ValueError):
    """A source file could not be converted into validated rows."""


def _coerce_value(key: str, value: str | None) -> Any:
    if value is None:
        raise ValueError("missing value")
    value = value.strip()
    if key in NUMERIC_FIELDS:
        if not value:
            raise ValueError("blank numeric value")
        number = float(value)
        if not isfinite(number):
            raise ValueError("non-finite numeric value")
        return int(number) if number.is_integer() else number
    return value


def read_csv(name: str, data_dir: Path | None = None) -> list[dict[str, Any]]:
    path = (data_dir or DATA_DIR) / name
    dataset = path.stem
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing_columns = sorted(REQUIRED_COLUMNS[dataset] - set(reader.fieldnames or []))
        if missing_columns:
            raise DataLoadError(f"缺少必需字段：{', '.join(missing_columns)}")

        rows: list[dict[str, Any]] = []
        for line_number, row in enumerate(reader, start=2):
            converted: dict[str, Any] = {}
            for key, value in row.items():
                if key is None:
                    raise DataLoadError(f"第 {line_number} 行包含多余字段")
                try:
                    converted[key] = _coerce_value(key, value)
                except (TypeError, ValueError) as exc:
                    detail = "为空" if value is None or not value.strip() else "不是有效数字"
                    raise DataLoadError(
                        f"第 {line_number} 行字段 {key} {detail}"
                    ) from exc
            rows.append(converted)
        return rows


def load_data(data_dir: Path | None = None) -> DataBundle:
    datasets: dict[str, list[dict[str, Any]]] = {}
    load_errors: list[str] = []
    for dataset in DATASET_NAMES:
        filename = f"{dataset}.csv"
        try:
            datasets[dataset] = read_csv(filename, data_dir)
        except FileNotFoundError:
            datasets[dataset] = []
            load_errors.append(f"{filename} 加载失败：文件不存在")
        except (DataLoadError, csv.Error, UnicodeError, OSError) as exc:
            datasets[dataset] = []
            load_errors.append(f"{filename} 加载失败：{exc}")

    return DataBundle(**datasets, load_errors=tuple(load_errors))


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


def _invalid_numeric_messages(rows: list[dict[str, Any]], dataset: str) -> list[str]:
    messages: list[str] = []
    numeric_columns = REQUIRED_COLUMNS[dataset] & NUMERIC_FIELDS
    for row in rows:
        row_id = row.get("product_id") or row.get("order_id") or row.get("campaign_id") or row.get("review_id") or "unknown"
        for key in numeric_columns:
            if key in row and not isinstance(row[key], (int, float)):
                messages.append(f"{dataset}.csv 字段 {key} 不是有效数字：{row_id}")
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
    errors: list[str] = list(data.load_errors)

    for name, rows in datasets.items():
        if not rows:
            warnings.append(f"{name}.csv 没有数据行")
        for column in _missing_columns(rows, name):
            errors.append(f"{name}.csv 缺少必需字段：{column}")
        errors.extend(_invalid_numeric_messages(rows, name))
        errors.extend(_negative_numeric_messages(rows, name))

    valid_product_ids = {row["product_id"] for row in data.products if row.get("product_id")}
    for name in ("orders", "traffic", "ads", "reviews"):
        for product_id in _unknown_product_ids(datasets[name], valid_product_ids):
            errors.append(f"{name}.csv 引用了 products.csv 中不存在的商品：{product_id}")
        associated_ids = {row["product_id"] for row in datasets[name] if row.get("product_id")}
        missing_associations = sorted(valid_product_ids - associated_ids)
        if missing_associations:
            warnings.append(
                f"{name}.csv 缺少以下商品的关联数据：{', '.join(missing_associations)}"
            )

    status = "attention" if errors else "warning" if warnings else "completed"
    return {
        "status": status,
        "row_counts": row_counts,
        "warnings": warnings,
        "errors": errors,
    }
