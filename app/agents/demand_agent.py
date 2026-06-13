from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from app.models.demand_item import DemandItem
from app.services.config import settings
from app.services.openai_client import get_openai_client


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "demand_agent.md"


class DemandAgent:
    """Finds market demand signals for digital services and products."""

    def __init__(self, openai_client: Any | None = None, model: str | None = None) -> None:
        self.openai_client = openai_client
        self.model = model or settings.openai_model
        self.prompt = PROMPT_PATH.read_text(encoding="utf-8")

    def collect(self, raw_items: Iterable[dict[str, str]] | None = None) -> list[DemandItem]:
        if raw_items is None:
            return []

        return [
            self.classify(
                source=item["source"],
                title=item["title"],
                text=item["text"],
                url=item.get("url"),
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
    ) -> DemandItem:
        result = self._classify_with_openai(
            source=source,
            title=title,
            text=text,
            url=url,
        )

        return DemandItem(
            source=source,
            title=title,
            description=text,
            url=url,
            category=result.get("category"),
            budget_min=result.get("budget_min"),
            budget_max=result.get("budget_max"),
            urgency=result.get("urgency"),
            client_intent=result.get("client_intent"),
            summary=result.get("summary"),
            reason=result.get("reason"),
            is_valid_demand=bool(result.get("is_valid_demand", False)),
        )

    def _classify_with_openai(
        self,
        *,
        source: str,
        title: str,
        text: str,
        url: str | None,
    ) -> dict[str, Any]:
        client = self.openai_client or get_openai_client()
        if client is None:
            raise RuntimeError("OPENAI_API_KEY is required to classify demand items.")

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
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("OpenAI returned an empty demand classification.")

        return self._parse_json(content)

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        return json.loads(cleaned.strip())
