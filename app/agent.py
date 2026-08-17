from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime
from statistics import mean
from typing import Any

from app.data_loader import DataBundle, validate_data_bundle


def money(value: float) -> float:
    return round(value, 2)


def ratio(numerator: float, denominator: float) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def percent(value: float) -> float:
    return round(value * 100, 2)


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


def parse_day(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


REVIEW_KEYWORDS = {
    "quality": ("质量", "坏", "故障", "漏水", "续航", "不准", "破损"),
    "logistics": ("物流", "快递", "包装", "破损", "慢"),
    "size": ("尺码", "偏大", "偏小", "尺寸"),
    "experience": ("难用", "复杂", "不舒服", "噪音", "刺激"),
    "service": ("客服", "售后", "退货", "退款"),
}


ISSUE_LABELS = {
    "quality": "产品质量/性能",
    "logistics": "物流包装",
    "size": "尺码规格",
    "experience": "使用体验",
    "service": "售后服务",
}


class EcommerceOpsAgent:
    """Rule-based operations agent with explainable business calculations."""

    def __init__(self, data: DataBundle) -> None:
        self.data = data
        self.data_health = validate_data_bundle(data)
        if self.data_health["errors"]:
            self.products = {}
            self.orders_by_product = {}
            self.traffic_by_product = {}
            self.ads_by_product = {}
            self.reviews_by_product = {}
            return

        self.products = {item["product_id"]: item for item in data.products}
        self.orders_by_product = self._group_by(data.orders, "product_id")
        self.traffic_by_product = {
            item["product_id"]: item for item in data.traffic
        }
        self.ads_by_product = self._group_by(data.ads, "product_id")
        self.reviews_by_product = self._group_by(data.reviews, "product_id")

    @staticmethod
    def _group_by(rows: list[dict[str, Any]], key: str) -> dict[str, list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[row[key]].append(row)
        return grouped

    def analyze(self) -> dict[str, Any]:
        data_health = self.data_health
        analysis_blocked = bool(data_health["errors"])
        products = [] if analysis_blocked else [self._product_metrics(product) for product in self.data.products]
        recommendations = self._recommend(products)
        overview = self._overview(products, recommendations)
        if analysis_blocked:
            overview.update(
                manual_analysis_minutes=0,
                agent_analysis_minutes=0,
                time_saved_minutes=0,
            )
        value_breakdown = self._value_breakdown(overview)
        priority_plan = self._priority_plan(recommendations)
        agent_steps = self._agent_steps(data_health, overview, recommendations, priority_plan)
        report = (
            self._blocked_report(data_health)
            if analysis_blocked
            else self._report(overview, priority_plan, products)
        )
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

    def _product_metrics(self, product: dict[str, Any]) -> dict[str, Any]:
        product_id = product["product_id"]
        orders = self.orders_by_product.get(product_id, [])
        ads = self.ads_by_product.get(product_id, [])
        reviews = self.reviews_by_product.get(product_id, [])
        traffic = self.traffic_by_product.get(product_id, {})
        data_presence = {
            "orders": bool(orders),
            "traffic": bool(traffic),
            "ads": bool(ads),
            "reviews": bool(reviews),
        }

        units = sum(order["quantity"] for order in orders)
        revenue = sum(order["revenue"] for order in orders)
        refunds = sum(order["refund_amount"] for order in orders)
        product_cost = units * product["cost_price"]
        ad_spend = sum(row["spend"] for row in ads)
        ad_revenue = sum(row["revenue_from_ads"] for row in ads)
        clicks = traffic.get("clicks", 0)
        conversions = traffic.get("conversions", 0)
        first_day = min((parse_day(row["order_date"]) for row in orders), default=date.today())
        last_day = max((parse_day(row["order_date"]) for row in orders), default=date.today())
        active_days = max((last_day - first_day).days + 1, 1)
        daily_units = units / active_days
        stock_days = product["stock"] / daily_units if daily_units else 999
        margin_per_unit = product["sale_price"] - product["cost_price"]
        gross_profit = revenue - product_cost - refunds - ad_spend
        negative_reviews = [row for row in reviews if row["rating"] <= 3]
        issue_counts = self._review_issue_counts(negative_reviews)

        return {
            "product_id": product_id,
            "product_name": product["product_name"],
            "category": product["category"],
            "sale_price": product["sale_price"],
            "cost_price": product["cost_price"],
            "stock": product["stock"],
            "safety_stock": product["safety_stock"],
            "lead_time_days": product["lead_time_days"],
            "data_presence": data_presence,
            "units_sold": units,
            "daily_units": round(daily_units, 2),
            "revenue": money(revenue),
            "refund_amount": money(refunds),
            "refund_rate": ratio(refunds, revenue),
            "gross_profit": money(gross_profit),
            "margin_per_unit": money(margin_per_unit),
            "traffic": {
                "impressions": traffic.get("impressions", 0),
                "clicks": clicks,
                "conversions": conversions,
                "conversion_rate": ratio(conversions, clicks),
            },
            "ads": {
                "spend": money(ad_spend),
                "revenue": money(ad_revenue),
                "roi": ratio(ad_revenue, ad_spend),
                "clicks": sum(row["clicks"] for row in ads),
                "conversions": sum(row["conversions"] for row in ads),
            },
            "reviews": {
                "count": len(reviews),
                "avg_rating": round(mean([row["rating"] for row in reviews]), 2) if reviews else 0,
                "negative_count": len(negative_reviews),
                "top_issues": issue_counts,
            },
            "stock_days": round(stock_days, 1),
        }

    def _review_issue_counts(self, reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
        counter: Counter[str] = Counter()
        for review in reviews:
            content = review["content"]
            for issue, keywords in REVIEW_KEYWORDS.items():
                if any(keyword in content for keyword in keywords):
                    counter[issue] += 1
        return [
            {"issue": issue, "label": ISSUE_LABELS[issue], "count": count}
            for issue, count in counter.most_common(3)
        ]

    def _recommend(self, products: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        return {
            "replenishment": self._replenishment_actions(products),
            "markdown": self._markdown_actions(products),
            "ads": self._ad_actions(products),
            "review_fixes": self._review_actions(products),
        }

    def _replenishment_actions(self, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
        actions = []
        for item in products:
            if not item["data_presence"]["orders"]:
                continue
            forecast_units = item["daily_units"] * (item["lead_time_days"] + 7)
            target_stock = max(item["safety_stock"], forecast_units)
            shortage = max(0, round(target_stock - item["stock"]))
            if shortage > 0:
                estimated_loss = shortage * item["margin_per_unit"]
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
        return sorted(actions, key=action_impact, reverse=True)

    def _markdown_actions(self, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
        actions = []
        for item in products:
            if not item["data_presence"]["orders"] or not item["data_presence"]["traffic"]:
                continue
            if item["stock_days"] > 45 and item["traffic"]["conversion_rate"] < 0.035:
                cash_release = item["stock"] * item["cost_price"] * 0.18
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
        return sorted(actions, key=action_impact, reverse=True)

    def _ad_actions(self, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
        actions = []
        for item in products:
            if not item["data_presence"]["ads"]:
                continue
            roi = item["ads"]["roi"]
            spend = item["ads"]["spend"]
            if spend <= 0:
                continue
            if roi < 1.4:
                saved = spend * 0.45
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
            elif roi > 3 and item["data_presence"]["orders"] and item["stock_days"] > 10:
                incremental_profit = spend * 0.2 * max(roi - 1, 0) * 0.35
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
        return sorted(actions, key=action_impact, reverse=True)

    def _review_actions(self, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
        actions = []
        for item in products:
            if not item["data_presence"]["orders"] or not item["data_presence"]["reviews"]:
                continue
            top_issues = item["reviews"]["top_issues"]
            if item["reviews"]["avg_rating"] < 4.2 or item["refund_rate"] > 0.08:
                issue_text = "、".join(issue["label"] for issue in top_issues) or "评价体验"
                refund_reduction = item["refund_amount"] * 0.25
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
        return sorted(actions, key=action_impact, reverse=True)

    def _overview(
        self, products: list[dict[str, Any]], recommendations: dict[str, list[dict[str, Any]]]
    ) -> dict[str, Any]:
        gmv = sum(item["revenue"] for item in products)
        refunds = sum(item["refund_amount"] for item in products)
        ad_spend = sum(item["ads"]["spend"] for item in products)
        gross_profit = sum(item["gross_profit"] for item in products)
        clicks = sum(item["traffic"]["clicks"] for item in products)
        conversions = sum(item["traffic"]["conversions"] for item in products)
        ad_revenue = sum(item["ads"]["revenue"] for item in products)
        stockout_loss = sum(row["estimated_impact"] for row in recommendations["replenishment"])
        ad_saving = sum(row["estimated_impact"] for row in recommendations["ads"] if row.get("type") == "stop")
        ad_profit = sum(row["estimated_impact"] for row in recommendations["ads"] if row.get("type") == "boost")
        review_profit = sum(row["estimated_impact"] for row in recommendations["review_fixes"])
        cash_release = sum(row["estimated_impact"] for row in recommendations["markdown"])
        projected_profit_lift = stockout_loss + ad_saving + ad_profit + review_profit

        return {
            "gmv": money(gmv),
            "gross_profit": money(gross_profit),
            "refund_rate": ratio(refunds, gmv),
            "conversion_rate": ratio(conversions, clicks),
            "ad_roi": ratio(ad_revenue, ad_spend),
            "ad_spend": money(ad_spend),
            "stockout_risk_count": len(recommendations["replenishment"]),
            "low_roi_ad_count": len([row for row in recommendations["ads"] if row["type"] == "stop"]),
            "review_risk_count": len(recommendations["review_fixes"]),
            "projected_profit_lift": money(projected_profit_lift),
            "ad_waste_saving": money(ad_saving),
            "ad_scale_profit": money(ad_profit),
            "review_profit_recovered": money(review_profit),
            "stockout_loss_prevented": money(stockout_loss),
            "inventory_cash_release": money(cash_release),
            "manual_analysis_minutes": 120,
            "agent_analysis_minutes": 5,
            "time_saved_minutes": 115,
        }

    def _value_breakdown(self, overview: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            {"label": "避免缺货损失", "value": overview["stockout_loss_prevented"], "type": "risk_avoidance"},
            {"label": "广告费节省", "value": overview["ad_waste_saving"], "type": "saving"},
            {"label": "广告加投利润", "value": overview["ad_scale_profit"], "type": "profit"},
            {"label": "评价治理利润", "value": overview["review_profit_recovered"], "type": "profit"},
            {"label": "库存现金释放", "value": overview["inventory_cash_release"], "type": "cash_release"},
            {"label": "分析时间节省", "value": overview["time_saved_minutes"], "type": "time"},
        ]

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

    def _agent_steps(
        self,
        data_health: dict[str, Any],
        overview: dict[str, Any],
        recommendations: dict[str, list[dict[str, Any]]],
        priority_plan: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        data_step = {
            "id": "data_health",
            "label": "数据体检",
            "status": data_health["status"],
            "summary": f"检查 5 类数据源，共 {sum(data_health['row_counts'].values())} 行记录。",
            "detail": "；".join(data_health["errors"] or data_health["warnings"] or ["字段和引用关系正常"]),
        }
        if data_health["errors"]:
            skipped_steps = [
                ("metrics", "经营指标计算", "数据校验未通过，未计算经营指标。"),
                ("risk_diagnosis", "风险识别", "数据校验未通过，未识别经营风险。"),
                ("value_estimation", "价值测算", "数据校验未通过，未测算建议价值。"),
                ("priority_plan", "行动排序", "数据校验未通过，未生成行动计划。"),
                ("report", "周报生成", "数据校验未通过，未生成经营分析周报。"),
            ]
            return [data_step] + [
                {
                    "id": step_id,
                    "label": label,
                    "status": "skipped",
                    "summary": summary,
                    "detail": "请先修复数据体检中的阻断问题。",
                }
                for step_id, label, summary in skipped_steps
            ]

        risk_count = (
            overview["stockout_risk_count"]
            + overview["low_roi_ad_count"]
            + overview["review_risk_count"]
        )
        return [
            data_step,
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

    def _report(
        self,
        overview: dict[str, Any],
        priority_plan: list[dict[str, Any]],
        products: list[dict[str, Any]],
    ) -> str:
        top_products = sorted(products, key=lambda row: row["gross_profit"], reverse=True)[:3]
        weak_products = sorted(products, key=lambda row: row["gross_profit"])[:2]
        lines = [
            "电商经营诊断 Agent 周报",
            "",
            f"本期 GMV 为 ¥{overview['gmv']:,}，毛利为 ¥{overview['gross_profit']:,}，广告 ROI 为 {overview['ad_roi']}。",
            f"Agent 识别出 {overview['stockout_risk_count']} 个缺货风险、{overview['low_roi_ad_count']} 个低 ROI 广告、{overview['review_risk_count']} 个评价/退款风险。",
            f"预计可带来 ¥{overview['projected_profit_lift']:,} 利润改善，并释放 ¥{overview['inventory_cash_release']:,} 库存现金。",
            "",
            "高价值商品：",
        ]
        lines.extend(
            f"- {item['product_name']}：毛利 ¥{item['gross_profit']:,}，库存覆盖 {item['stock_days']} 天。"
            for item in top_products
        )
        lines.append("")
        lines.append("需要关注商品：")
        lines.extend(
            f"- {item['product_name']}：毛利 ¥{item['gross_profit']:,}，退款率 {percent(item['refund_rate'])}%，广告 ROI {item['ads']['roi']}。"
            for item in weak_products
        )
        lines.append("")
        lines.append("下周行动优先级：")
        for action in priority_plan[:8]:
            value = action["estimated_impact"]
            lines.append(f"- {action['product_name']}：{action['action']}，预计影响 ¥{value:,}。")
        return "\n".join(lines)

    def _blocked_report(self, data_health: dict[str, Any]) -> str:
        lines = [
            "电商经营诊断 Agent 周报",
            "",
            "分析未完成：源数据存在阻断性问题。",
            "请修复以下问题后重新运行分析：",
        ]
        lines.extend(f"- {error}" for error in data_health["errors"])
        return "\n".join(lines)
