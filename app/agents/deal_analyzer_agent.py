from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.config import settings
from app.services.guardrails import apply_guardrails
from app.services.openai_client import get_openai_client


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "deal_analyzer.md"


class DealAnalyzerAgent:
    """Estimates match quality, expected margin, and delivery risks."""

    def __init__(self, openai_client: Any | None = None, model: str | None = None) -> None:
        self.openai_client = openai_client
        self.model = model or settings.openai_model
        self.prompt = PROMPT_PATH.read_text(encoding="utf-8")

    def analyze(
        self,
        demand_item: DemandItem | list[DemandItem],
        supply_items: list[SupplyItem],
    ) -> list[DealMatch]:
        if isinstance(demand_item, list):
            matches: list[DealMatch] = []
            for item in demand_item:
                matches.extend(self.analyze(item, supply_items))
            return sorted(matches, key=lambda match: match.final_score, reverse=True)

        if not getattr(demand_item, "is_valid_demand", True):
            return []

        matches = [
            self._analyze_pair(demand_item, supply_item)
            for supply_item in supply_items
            if getattr(supply_item, "is_valid_supply", True)
        ]
        return sorted(matches, key=lambda match: match.final_score, reverse=True)

    def _analyze_pair(
        self,
        demand_item: DemandItem,
        supply_item: SupplyItem,
    ) -> DealMatch:
        category_match = self._category_match(demand_item.category, supply_item.category)
        result = self._analyze_with_openai(demand_item, supply_item, category_match)
        expected_revenue = self._expected_revenue(demand_item)
        expected_cost = self._expected_cost(supply_item)
        estimated_margin = result.get("estimated_margin")
        if estimated_margin is None and expected_revenue is not None and expected_cost is not None:
            estimated_margin = expected_revenue - expected_cost

        fit_score = self._clamp_score(result.get("fit_score", 0))
        complexity_score = self._clamp_score(result.get("complexity_score", 50))
        risk_score = self._clamp_score(result.get("risk_score", 50))
        if result.get("final_score") is None:
            final_score = self.calculate_final_score(
                fit_score=fit_score,
                estimated_margin=estimated_margin,
                expected_revenue=expected_revenue,
                complexity_score=complexity_score,
                risk_score=risk_score,
                category_match=category_match,
            )
        else:
            final_score = self._clamp_score(result["final_score"])
        recommendation = result.get("recommendation") or self.recommend(final_score)

        deal_match = DealMatch(
            demand_item_id=demand_item.id,
            supply_item_id=supply_item.id,
            title=f"{demand_item.title} -> {supply_item.title}",
            analysis=result.get("analysis") or result.get("why"),
            expected_revenue=expected_revenue,
            expected_cost=expected_cost,
            expected_margin=estimated_margin,
            fit_score=fit_score,
            complexity_score=complexity_score,
            risk_score=risk_score,
            final_score=final_score,
            recommendation=recommendation,
            why=result.get("why"),
            questions_to_client=self._json_list(result.get("questions_to_client")),
            questions_to_supplier=self._json_list(result.get("questions_to_supplier")),
            score=final_score,
            status="new",
        )
        apply_guardrails(deal_match, demand_item, supply_item)
        return deal_match

    def _analyze_with_openai(
        self,
        demand_item: DemandItem,
        supply_item: SupplyItem,
        category_match: bool,
    ) -> dict[str, Any]:
        client = self.openai_client or get_openai_client()
        if client is None:
            raise RuntimeError("OPENAI_API_KEY is required to analyze deal matches.")

        response = client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": self.prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "category_match": category_match,
                            "demand": self._demand_payload(demand_item),
                            "supply": self._supply_payload(supply_item),
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("OpenAI returned an empty deal analysis.")
        return self._parse_json(content)

    @staticmethod
    def calculate_final_score(
        *,
        fit_score: float,
        estimated_margin: float | None,
        expected_revenue: float | None,
        complexity_score: float,
        risk_score: float,
        category_match: bool,
    ) -> float:
        if estimated_margin is None or expected_revenue in (None, 0):
            margin_score = 40.0
        else:
            margin_score = max(0.0, min(100.0, estimated_margin / expected_revenue * 100))

        category_multiplier = 1.0 if category_match else 0.65
        raw_score = (
            fit_score * 0.45
            + margin_score * 0.25
            + (100 - complexity_score) * 0.15
            + (100 - risk_score) * 0.15
        )
        return round(max(0.0, min(100.0, raw_score * category_multiplier)), 2)

    @staticmethod
    def recommend(final_score: float) -> str:
        if final_score >= 85:
            return "excellent"
        if final_score >= 70:
            return "good"
        if final_score >= 50:
            return "maybe"
        return "reject"

    @staticmethod
    def _category_match(demand_category: str | None, supply_category: str | None) -> bool:
        if not demand_category or not supply_category:
            return False
        return demand_category.strip().lower() == supply_category.strip().lower()

    @staticmethod
    def _expected_revenue(demand_item: DemandItem) -> float | None:
        return demand_item.budget_max or demand_item.budget_min

    @staticmethod
    def _expected_cost(supply_item: SupplyItem) -> float | None:
        return supply_item.price or supply_item.cost_max or supply_item.cost_min

    @staticmethod
    def _clamp_score(value: Any) -> float:
        return max(0.0, min(100.0, float(value)))

    @staticmethod
    def _demand_payload(demand_item: DemandItem) -> dict[str, Any]:
        return {
            "id": demand_item.id,
            "title": demand_item.title,
            "category": demand_item.category,
            "budget_min": demand_item.budget_min,
            "budget_max": demand_item.budget_max,
            "urgency": demand_item.urgency,
            "client_intent": demand_item.client_intent,
            "summary": demand_item.summary,
            "description": demand_item.description,
        }

    @staticmethod
    def _supply_payload(supply_item: SupplyItem) -> dict[str, Any]:
        return {
            "id": supply_item.id,
            "title": supply_item.title,
            "category": supply_item.category,
            "price": supply_item.price,
            "cost_min": supply_item.cost_min,
            "cost_max": supply_item.cost_max,
            "delivery_time": supply_item.delivery_time,
            "seller_rating": supply_item.seller_rating,
            "solution_type": supply_item.solution_type,
            "summary": supply_item.summary,
            "description": supply_item.description,
        }

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        return json.loads(cleaned.strip())

    @staticmethod
    def _json_list(value: Any) -> str:
        if value is None:
            return "[]"
        if isinstance(value, list):
            return json.dumps(value, ensure_ascii=False)
        return json.dumps([str(value)], ensure_ascii=False)
