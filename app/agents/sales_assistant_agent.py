from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.config import settings
from app.services.openai_client import get_openai_client


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "sales_assistant.md"


class SalesAssistantAgent:
    """Prepares outreach angles and Telegram summaries for selected deals."""

    def __init__(self, openai_client: Any | None = None, model: str | None = None) -> None:
        self.openai_client = openai_client
        self.model = model or settings.openai_model
        self.prompt = PROMPT_PATH.read_text(encoding="utf-8")

    def prepare_deal_materials(
        self,
        *,
        deal_match: DealMatch,
        demand_item: DemandItem,
        supply_item: SupplyItem,
    ) -> dict[str, Any]:
        result = self._generate_with_openai(
            deal_match=deal_match,
            demand_item=demand_item,
            supply_item=supply_item,
        )

        return {
            "client_reply": result.get("client_reply", ""),
            "clarifying_questions": result.get("clarifying_questions", []),
            "supplier_message": result.get("supplier_message", ""),
            "deal_plan": result.get("deal_plan", []),
        }

    def prepare_summary(self, deal_matches: list[DealMatch]) -> str:
        if not deal_matches:
            return "No promising digital arbitrage deals found today."
        return "\n".join(match.title for match in deal_matches)

    def _generate_with_openai(
        self,
        *,
        deal_match: DealMatch,
        demand_item: DemandItem,
        supply_item: SupplyItem,
    ) -> dict[str, Any]:
        client = self.openai_client or get_openai_client()
        if client is None:
            raise RuntimeError("OPENAI_API_KEY is required to prepare sales materials.")

        response = client.chat.completions.create(
            model=self.model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": self.prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "deal_match": self._deal_payload(deal_match),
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
            raise ValueError("OpenAI returned empty sales materials.")
        return self._parse_json(content)

    @staticmethod
    def _deal_payload(deal_match: DealMatch) -> dict[str, Any]:
        return {
            "id": deal_match.id,
            "title": deal_match.title,
            "analysis": deal_match.analysis,
            "expected_revenue": deal_match.expected_revenue,
            "expected_cost": deal_match.expected_cost,
            "expected_margin": deal_match.expected_margin,
            "fit_score": deal_match.fit_score,
            "complexity_score": deal_match.complexity_score,
            "risk_score": deal_match.risk_score,
            "final_score": deal_match.final_score,
            "recommendation": deal_match.recommendation,
        }

    @staticmethod
    def _demand_payload(demand_item: DemandItem) -> dict[str, Any]:
        return {
            "id": demand_item.id,
            "source": demand_item.source,
            "title": demand_item.title,
            "description": demand_item.description,
            "category": demand_item.category,
            "budget_min": demand_item.budget_min,
            "budget_max": demand_item.budget_max,
            "urgency": demand_item.urgency,
            "client_intent": demand_item.client_intent,
            "summary": demand_item.summary,
            "url": demand_item.url,
        }

    @staticmethod
    def _supply_payload(supply_item: SupplyItem) -> dict[str, Any]:
        return {
            "id": supply_item.id,
            "source": supply_item.source,
            "title": supply_item.title,
            "description": supply_item.description,
            "category": supply_item.category,
            "price": supply_item.price,
            "cost_min": supply_item.cost_min,
            "cost_max": supply_item.cost_max,
            "delivery_time": supply_item.delivery_time,
            "seller_rating": supply_item.seller_rating,
            "solution_type": supply_item.solution_type,
            "summary": supply_item.summary,
            "url": supply_item.url,
        }

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        return json.loads(cleaned.strip())
