# EcomPilot MVP Enhancement Design

## Goal

Build EcomPilot into a stronger ecommerce operations diagnosis Agent demo. The product should feel like a small operations system, not a generic chatbot: it reads ecommerce operating data, diagnoses business problems, recommends next actions, and quantifies the expected business value of each recommendation.

The first enhanced version keeps the current FastAPI, CSV, and static frontend architecture so the project remains simple to run and easy to explain.

## Target User

The target user is an ecommerce operator or store manager who needs a weekly operating diagnosis across products, inventory, ads, conversion, refunds, and customer reviews. They care less about chatting with a bot and more about knowing what to do next, why it matters, and how much money the action may affect.

## Scope

In scope:

- Keep the existing runnable FastAPI app and static dashboard.
- Analyze products, orders, traffic, ads, and reviews from CSV data.
- Add a visible Agent diagnosis flow that shows the steps the system performed.
- Improve recommendation structure so each action has priority, type, reason, impact amount, and calculation basis.
- Add business value breakdowns for profit lift, ad spend savings, avoided stockout loss, inventory cash release, and time saved.
- Generate a weekly natural-language operating report.
- Add core tests for metric calculation, recommendation classification, business impact values, and priority sorting.

Out of scope for this version:

- Full SaaS authentication, billing, organizations, or user roles.
- Database persistence.
- Mandatory LLM API dependency.
- Multi-store workflow management.
- Real marketplace integrations.

## Architecture

The app remains a small monolith:

- `app/main.py`: FastAPI entrypoints.
- `app/data_loader.py`: CSV loading and basic field coercion.
- `app/agent.py`: orchestration layer for analysis and report output.
- `app/static/index.html`: frontend dashboard.
- `data/`: demo dataset.

The enhanced design separates responsibilities inside the backend without forcing a large framework migration:

- Metrics layer: computes per-product and overall operating metrics.
- Diagnosis layer: identifies risks and opportunities.
- Business impact layer: estimates value from each action.
- Report layer: turns diagnosis results into an operator-facing weekly report.
- API layer: exposes dashboard payloads, report payloads, and optional data validation results.

These can start as focused functions or small classes in `app/agent.py`. If the file becomes hard to navigate, split into modules such as `metrics.py`, `diagnosis.py`, and `reporting.py`.

## Data Flow

1. Load CSV files for products, orders, traffic, ads, and reviews.
2. Run data health checks:
   - Required file and field presence.
   - Row counts by source.
   - Products missing related orders, traffic, ads, or reviews.
   - Numeric values that are negative where they should not be.
3. Compute operating metrics:
   - GMV.
   - Gross profit.
   - Units sold.
   - Daily sales.
   - Stock coverage days.
   - Conversion rate.
   - Refund rate.
   - Ad ROI.
   - Review rating and negative review themes.
4. Run diagnosis rules:
   - Replenish products with expected demand above available stock.
   - Mark down high-stock, low-conversion products.
   - Stop or revise low-ROI ads.
   - Increase budget for high-ROI ads with enough inventory.
   - Prioritize review and refund issues that are likely hurting conversion.
5. Estimate business impact:
   - Avoided stockout loss from replenishment.
   - Saved ad spend from stopping poor campaigns.
   - Incremental profit from scaling efficient campaigns.
   - Refund reduction from fixing review-driven issues.
   - Cash release from markdown or inventory clearing.
6. Sort actions into a weekly priority plan by urgency and expected impact.
7. Return dashboard-ready JSON and a plain-language report.

## Agent Diagnosis Flow

The dashboard should expose the Agent flow as a first-class part of the product. A user should be able to see:

- Data checked.
- Metrics calculated.
- Risks found.
- Value estimated.
- Actions prioritized.
- Weekly report generated.

Each step should have:

- A status such as `completed`, `warning`, or `attention`.
- A short summary.
- A count or value where useful.
- Optional detail for explaining what triggered the step.

This makes the system feel like an analysis Agent with transparent reasoning, while still remaining deterministic and reproducible.

## Recommendation Model

Every recommendation should include:

- `id`: stable action identifier.
- `category`: replenishment, markdown, ads, review_fix, or conversion.
- `product_id` and `product_name`.
- `priority`: high, medium, or low.
- `action`: concise operator instruction.
- `reason`: business explanation.
- `impact_type`: profit, saving, cash_release, or risk_avoidance.
- `estimated_impact`: money value.
- `calculation`: short human-readable formula or basis.
- `evidence`: source metrics used by the rule.

The frontend can render these as action cards and sort them by priority and estimated impact.

## Business Value Rules

Use deterministic assumptions that are easy to explain:

- Replenishment value equals forecast shortage units multiplied by margin per unit.
- Low-ROI ad saving equals a fixed percentage of current spend that can be paused or reallocated.
- High-ROI ad scale value equals incremental budget multiplied by estimated contribution margin.
- Review fix value equals a conservative percentage of current refund amount or conversion loss.
- Markdown cash release equals inventory cost multiplied by an expected clearance percentage.
- Time saved equals a fixed comparison between manual weekly analysis and Agent-assisted analysis.

These assumptions should be visible in calculations so the demo can be defended in a project review.

## Frontend Design

The first screen is an operations dashboard, not a marketing landing page.

Required sections:

- KPI strip: projected profit lift, ad savings, avoided stockout loss, analysis time saved.
- Agent flow panel: the diagnosis steps and their statuses.
- Action plan: prioritized recommendation cards with business impact.
- Product diagnosis table: sales, stock coverage, ROI, refund rate, conversion rate, rating.
- Business value breakdown: where the estimated value comes from.
- Weekly report: plain-language diagnosis and next-week priorities.

The frontend can remain plain HTML, CSS, and JavaScript. Visual polish should focus on scanability, dense operational information, and clear hierarchy.

## API Design

Existing endpoints remain:

- `GET /api/health`
- `GET /api/dashboard`
- `GET /api/report`

The dashboard response should include:

- `overview`
- `data_health`
- `agent_steps`
- `products`
- `recommendations`
- `value_breakdown`
- `priority_plan`
- `report`

Optional endpoint if implementation time allows:

- `POST /api/analyze`: accepts uploaded CSV files and returns an analysis without replacing demo data.

If upload support is added, it should validate files and return clear errors for missing columns or invalid numeric values.

## Error Handling

The app should fail with useful messages for:

- Missing CSV files.
- Missing required columns.
- Invalid numeric fields.
- Empty datasets.
- Products referenced by orders, ads, traffic, or reviews that do not exist in `products.csv`.

The dashboard should show a readable failure state instead of silently rendering blank sections.

## Testing

Add focused tests around the stable business logic:

- CSV numeric coercion.
- Product metric calculation.
- Stockout recommendation detection.
- Low-ROI and high-ROI ad recommendation classification.
- Review issue extraction.
- Business impact totals in `overview` and `value_breakdown`.
- Priority plan sorting.

The tests should run without network access and without an LLM key.

## Success Criteria

The enhanced MVP is successful when:

- The app starts locally with one command.
- `/api/dashboard`, `/api/report`, and `/api/health` return valid responses.
- The dashboard clearly shows the Agent diagnosis flow and prioritized actions.
- Every major recommendation has a quantified business value and calculation basis.
- The weekly report tells an operator what to do next week.
- Core tests pass.

