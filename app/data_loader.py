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

