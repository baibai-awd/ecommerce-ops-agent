# EcomPilot: Ecommerce Operations Diagnosis Agent

EcomPilot is a runnable demo project for an ecommerce operations diagnosis agent. It analyzes
sales, inventory, traffic, ad spend, and reviews, then produces quantified business
recommendations, an explainable Agent diagnosis flow, a business value breakdown, and a weekly
operations report.

The project is designed for portfolio/course demos:

- Finds stockout risks, slow-moving products, low ROI ads, and review pain points.
- Produces an operations report with action items.
- Quantifies expected profit lift, wasted ad spend reduction, stockout loss avoided,
  and analysis time saved.
- Runs without an LLM API key. The agent logic is deterministic and explainable.

## Start

From this folder:

```bash
uv run uvicorn app.main:app --reload --port 8020
```

Open:

```text
http://127.0.0.1:8020
```

## API

```text
GET /api/dashboard
GET /api/report
GET /api/health
```

`GET /api/dashboard` returns:

- `overview`: GMV, gross profit, refund rate, conversion rate, ad ROI, and projected impact.
- `data_health`: row counts, warnings, and errors from source data checks.
- `agent_steps`: the deterministic diagnosis flow from data checks to report generation.
- `products`: per-product operating metrics.
- `recommendations`: grouped actions for replenishment, markdown, ads, and review fixes.
- `value_breakdown`: quantified value sources.
- `priority_plan`: flattened next-week action list sorted by priority and impact.
- `report`: natural-language weekly operations report.

## Data

The demo data lives in `data/`:

- `products.csv`: price, cost, stock, safety stock, lead time.
- `orders.csv`: order revenue, quantity, refund amount.
- `traffic.csv`: impressions, clicks, conversions.
- `ads.csv`: campaign spend and ad-attributed revenue.
- `reviews.csv`: ratings and review text.

## Business Metrics

```text
GMV = sum(order revenue)
Gross profit = revenue - product cost - refund amount - ad spend
Conversion rate = traffic conversions / clicks
Ad ROI = ad-attributed revenue / ad spend
Refund rate = refund amount / revenue
Stock coverage days = current stock / average daily sales
Stockout risk = stock < forecast demand during lead time + 7 days
```

## Quantified Demo Result

The dashboard reports:

- Projected profit lift from recommended actions.
- Wasteful ad spend that can be reduced.
- Stockout loss that can be prevented.
- Inventory cash that can be released from slow-moving products.
- Manual analysis time reduced from 120 minutes to 5 minutes.

## Test

```bash
uv run pytest -v
```
