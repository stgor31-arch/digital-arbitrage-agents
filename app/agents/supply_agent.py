from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from app.models.supply_item import SupplyItem
from app.services.config import settings
from app.services.openai_client import get_openai_client


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "supply_agent.md"


class SupplyAgent:
    """Finds suppliers that can fulfill detected digital demand."""

    def __init__(self, openai_client: Any | None = None, model: str | None = None) -> None:
        self.openai_client = openai_client
        self.model = model or settings.openai_model
        self.prompt = PROMPT_PATH.read_text(encoding="utf-8")

    def collect(self, raw_items: Iterable[dict[str, Any]] | None = None) -> list[SupplyItem]:
        if raw_items is None:
            return []

        return [
            self.classify(
                source=item["source"],
                title=item["title"],
                text=item["text"],
                url=item.get("url"),
                price=item.get("price"),
            )
            for item in raw_items
        ]

    def classify(
        self,
        *,
        source: str,
        title: str,
        text: str,
        url: str | None = None,
        price: float | None = None,
    ) -> SupplyItem:
        result = self._classify_with_openai(
            source=source,
            title=title,
            text=text,
            url=url,
            price=price,
        )
        normalized_price = result.get("price", price)

        return SupplyItem(
            source=source,
            title=title,
            description=text,
            url=url,
            category=result.get("category"),
            price=normalized_price,
            cost_min=normalized_price,
            cost_max=normalized_price,
            delivery_time=result.get("delivery_time"),
            seller_rating=result.get("seller_rating"),
            solution_type=result.get("solution_type", "unknown"),
            summary=result.get("summary"),
            risk_notes=result.get("risk_notes"),
            is_valid_supply=bool(result.get("is_valid_supply", False)),
        )

    def _classify_with_openai(
        self,
        *,
        source: str,
        title: str,
        text: str,
        url: str | None,
        price: float | None,
    ) -> dict[str, Any]:
        client = self.openai_client or get_openai_client()
        if client is None:
            raise RuntimeError("OPENAI_API_KEY is required to classify supply items.")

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
                            "source": source,
                            "title": title,
                            "text": text,
                            "url": url,
                            "price": price,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("OpenAI returned an empty supply classification.")

        return self._parse_json(content)

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        return json.loads(cleaned.strip())
