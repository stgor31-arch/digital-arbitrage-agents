from __future__ import annotations

import json
from pathlib import Path

from app.agents.deal_analyzer_agent import DealAnalyzerAgent
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.database import (
    SessionLocal,
    create_deal_match,
    create_demand_item,
    create_supply_item,
    get_top_deals,
    init_db,
)

SAMPLE_DATA_DIR = Path(__file__).resolve().parents[1] / "sample_data"
SAMPLE_DEMAND_PATH = SAMPLE_DATA_DIR / "demand.json"
SAMPLE_SUPPLY_PATH = SAMPLE_DATA_DIR / "supply.json"


class SampleDealAnalyzerAgent(DealAnalyzerAgent):
    """Deterministic analyzer for local sample data without OpenAI calls."""

    def _analyze_with_openai(
        self,
        demand_item: DemandItem,
        supply_item: SupplyItem,
        category_match: bool,
    ) -> dict:
        expected_revenue = self._expected_revenue(demand_item) or 0
        expected_cost = self._expected_cost(supply_item) or 0
        complexity_score = self._complexity_for_solution_type(supply_item.solution_type)
        risk_score = self._risk_for_supply(supply_item, category_match)
        fit_score = 90 if category_match else 35

        return {
            "fit_score": fit_score,
            "estimated_margin": expected_revenue - expected_cost,
            "complexity_score": complexity_score,
            "risk_score": risk_score,
            "final_score": self.calculate_final_score(
                fit_score=fit_score,
                estimated_margin=expected_revenue - expected_cost,
                expected_revenue=expected_revenue,
                complexity_score=complexity_score,
                risk_score=risk_score,
                category_match=category_match,
            ),
            "recommendation": "good" if category_match else "reject",
            "why": "Sample heuristic analysis based on category, budget, price, and solution type.",
            "questions_to_client": [
                "What exact deliverables and acceptance criteria do you expect?"
            ],
            "questions_to_supplier": [
                "Can you confirm license, customization scope, and final price?"
            ],
            "analysis": "Sample heuristic analysis based on category, budget, price, and solution type.",
        }

    @staticmethod
    def _complexity_for_solution_type(solution_type: str | None) -> int:
        return {
            "ready_template": 20,
            "no_code_template": 25,
            "paid_script": 30,
            "open_source_code": 45,
            "freelancer_service": 55,
        }.get(solution_type or "unknown", 65)

    @staticmethod
    def _risk_for_supply(supply_item: SupplyItem, category_match: bool) -> int:
        if not category_match:
            return 70
        return {
            "ready_template": 20,
            "no_code_template": 25,
            "paid_script": 35,
            "open_source_code": 45,
            "freelancer_service": 40,
        }.get(supply_item.solution_type or "unknown", 60)


def load_json(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_sample_data() -> tuple[int, int, int]:
    init_db()
    demand_rows = load_json(SAMPLE_DEMAND_PATH)
    supply_rows = load_json(SAMPLE_SUPPLY_PATH)
    analyzer = SampleDealAnalyzerAgent()

    with SessionLocal() as db:
        demand_items = [
            create_demand_item(
                db,
                source=row["source"],
                title=row["title"],
                description=row.get("description"),
                category=row.get("category"),
                budget_min=row.get("budget_min"),
                budget_max=row.get("budget_max"),
                urgency=row.get("urgency"),
                client_intent=row.get("client_intent"),
                summary=row.get("summary"),
                reason=row.get("reason"),
                is_valid_demand=row.get("is_valid_demand", True),
                url=row.get("url"),
            )
            for row in demand_rows
        ]
        supply_items = [
            create_supply_item(
                db,
                source=row["source"],
                title=row["title"],
                description=row.get("description"),
                category=row.get("category"),
                price=row.get("price"),
                cost_min=row.get("cost_min"),
                cost_max=row.get("cost_max"),
                delivery_time=row.get("delivery_time"),
                seller_rating=row.get("seller_rating"),
                solution_type=row.get("solution_type"),
                summary=row.get("summary"),
                risk_notes=row.get("risk_notes"),
                is_valid_supply=row.get("is_valid_supply", True),
                url=row.get("url"),
            )
            for row in supply_rows
        ]

        analyzed_deals = analyzer.analyze(demand_items, supply_items)
        for deal in analyzed_deals:
            create_deal_match(
                db,
                demand_item_id=deal.demand_item_id,
                supply_item_id=deal.supply_item_id,
                title=deal.title,
                analysis=deal.analysis,
                expected_revenue=deal.expected_revenue,
                expected_cost=deal.expected_cost,
                expected_margin=deal.expected_margin,
                fit_score=deal.fit_score,
                complexity_score=deal.complexity_score,
                risk_score=deal.risk_score,
                final_score=deal.final_score,
                recommendation=deal.recommendation,
                why=deal.why,
                questions_to_client=deal.questions_to_client,
                questions_to_supplier=deal.questions_to_supplier,
                score=deal.score,
                status=deal.status,
            )

        top_deals = get_top_deals(db, limit=10)
        print_top_deals(top_deals)

    return len(demand_items), len(supply_items), len(analyzed_deals)


def print_top_deals(deals) -> None:
    print("\nTop deals")
    print("---------")
    if not deals:
        print("No deals found.")
        return

    for index, deal in enumerate(deals, start=1):
        margin = "n/a" if deal.expected_margin is None else f"${deal.expected_margin:.0f}"
        print(
            f"{index}. #{deal.id} {deal.title} | "
            f"score={deal.final_score:.2f} | "
            f"margin={margin} | "
            f"recommendation={deal.recommendation} | "
            f"status={deal.status}"
        )


def main() -> None:
    demand_count, supply_count, deal_count = load_sample_data()
    print(
        f"\nLoaded {demand_count} demand item(s), "
        f"{supply_count} supply item(s), analyzed {deal_count} deal(s)."
    )


if __name__ == "__main__":
    main()
