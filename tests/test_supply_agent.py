import json
from types import SimpleNamespace

import pytest

from app.agents.supply_agent import SupplyAgent


class FakeOpenAIClient:
    def __init__(self, responses: list[dict]) -> None:
        self.responses = responses
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create_completion)
        )

    def _create_completion(self, **kwargs):
        response = self.responses.pop(0)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=json.dumps(response))
                )
            ]
        )


@pytest.mark.parametrize(
    ("raw_item", "classification", "expected"),
    [
        (
            {
                "source": "gumroad",
                "title": "Telegram bot template",
                "text": "Ready-made Telegram ordering bot template with admin panel.",
                "url": "https://example.com/template",
                "price": 49,
            },
            {
                "category": "telegram_bot",
                "price": 49,
                "delivery_time": "instant",
                "seller_rating": 4.8,
                "solution_type": "ready_template",
                "summary": "Ready Telegram bot template for orders.",
                "risk_notes": "Check template license.",
                "is_valid_supply": True,
            },
            {
                "category": "telegram_bot",
                "price": 49,
                "delivery_time": "instant",
                "seller_rating": 4.8,
                "solution_type": "ready_template",
                "is_valid_supply": True,
            },
        ),
        (
            {
                "source": "fiverr",
                "title": "I will create Excel dashboards",
                "text": "Freelancer service: I build Excel dashboards and automation in 3 days.",
                "url": "https://example.com/freelancer",
                "price": 120,
            },
            {
                "category": "spreadsheet",
                "price": 120,
                "delivery_time": "3 days",
                "seller_rating": 4.9,
                "solution_type": "freelancer_service",
                "summary": "Freelancer offers Excel dashboard creation.",
                "risk_notes": "Confirm revision scope.",
                "is_valid_supply": True,
            },
            {
                "category": "spreadsheet",
                "price": 120,
                "delivery_time": "3 days",
                "seller_rating": 4.9,
                "solution_type": "freelancer_service",
                "is_valid_supply": True,
            },
        ),
        (
            {
                "source": "github",
                "title": "Open-source invoice generator",
                "text": "MIT licensed Python app for generating invoices from CSV files.",
                "url": "https://example.com/repo",
                "price": None,
            },
            {
                "category": "automation",
                "price": None,
                "delivery_time": "instant",
                "seller_rating": None,
                "solution_type": "open_source_code",
                "summary": "Open-source invoice generation code.",
                "risk_notes": "Check license and maintenance status.",
                "is_valid_supply": True,
            },
            {
                "category": "automation",
                "price": None,
                "delivery_time": "instant",
                "seller_rating": None,
                "solution_type": "open_source_code",
                "is_valid_supply": True,
            },
        ),
        (
            {
                "source": "codecanyon",
                "title": "Paid SaaS script",
                "text": "Complete PHP SaaS script with payments, admin panel, and docs.",
                "url": "https://example.com/script",
                "price": 79,
            },
            {
                "category": "website",
                "price": 79,
                "delivery_time": "instant",
                "seller_rating": 4.4,
                "solution_type": "paid_script",
                "summary": "Paid SaaS script with admin features.",
                "risk_notes": "Check license and update policy.",
                "is_valid_supply": True,
            },
            {
                "category": "website",
                "price": 79,
                "delivery_time": "instant",
                "seller_rating": 4.4,
                "solution_type": "paid_script",
                "is_valid_supply": True,
            },
        ),
        (
            {
                "source": "notion_marketplace",
                "title": "CRM Notion template",
                "text": "No-code Notion CRM template for freelancers and agencies.",
                "url": "https://example.com/notion",
                "price": 19,
            },
            {
                "category": "no_code",
                "price": 19,
                "delivery_time": "instant",
                "seller_rating": 4.7,
                "solution_type": "no_code_template",
                "summary": "No-code CRM template for Notion.",
                "risk_notes": "Check customization limits.",
                "is_valid_supply": True,
            },
            {
                "category": "no_code",
                "price": 19,
                "delivery_time": "instant",
                "seller_rating": 4.7,
                "solution_type": "no_code_template",
                "is_valid_supply": True,
            },
        ),
        (
            {
                "source": "forum",
                "title": "Need a developer",
                "text": "Looking for someone to build a Telegram bot for my shop.",
                "url": "https://example.com/demand",
                "price": None,
            },
            {
                "category": "telegram_bot",
                "price": None,
                "delivery_time": None,
                "seller_rating": None,
                "solution_type": "unknown",
                "summary": "This is buyer demand, not supply.",
                "risk_notes": "Not a supply offer.",
                "is_valid_supply": False,
            },
            {
                "category": "telegram_bot",
                "price": None,
                "delivery_time": None,
                "seller_rating": None,
                "solution_type": "unknown",
                "is_valid_supply": False,
            },
        ),
    ],
)
def test_supply_agent_classifies_offer_types(raw_item, classification, expected) -> None:
    agent = SupplyAgent(openai_client=FakeOpenAIClient([classification]))

    supply = agent.classify(**raw_item)

    assert supply.source == raw_item["source"]
    assert supply.title == raw_item["title"]
    assert supply.description == raw_item["text"]
    assert supply.url == raw_item["url"]
    assert supply.category == expected["category"]
    assert supply.price == expected["price"]
    assert supply.cost_min == expected["price"]
    assert supply.cost_max == expected["price"]
    assert supply.delivery_time == expected["delivery_time"]
    assert supply.seller_rating == expected["seller_rating"]
    assert supply.solution_type == expected["solution_type"]
    assert supply.risk_notes == classification["risk_notes"]
    assert supply.is_valid_supply is expected["is_valid_supply"]


def test_supply_agent_collects_raw_items() -> None:
    agent = SupplyAgent(
        openai_client=FakeOpenAIClient(
            [
                {
                    "category": "website",
                    "price": 59,
                    "delivery_time": "instant",
                    "seller_rating": 4.6,
                    "solution_type": "ready_template",
                    "summary": "Ready landing page template.",
                    "risk_notes": "Check license.",
                    "is_valid_supply": True,
                }
            ]
        )
    )

    items = agent.collect(
        [
            {
                "source": "marketplace",
                "title": "Landing page template",
                "text": "HTML landing page template for SaaS products.",
                "url": "https://example.com/landing",
                "price": 59,
            }
        ]
    )

    assert len(items) == 1
    assert items[0].solution_type == "ready_template"
    assert items[0].is_valid_supply is True
