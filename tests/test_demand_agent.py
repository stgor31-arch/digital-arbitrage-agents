import json
from types import SimpleNamespace

import pytest

from app.agents.demand_agent import DemandAgent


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
                "source": "telegram",
                "title": "Need Telegram bot for orders",
                "text": "Looking for someone to build a Telegram bot for taking cafe orders this week. Budget around $300-500.",
                "url": "https://example.com/telegram-bot",
            },
            {
                "category": "telegram_bot",
                "budget_min": 300,
                "budget_max": 500,
                "urgency": "high",
                "client_intent": "outsource",
                "summary": "Client needs a Telegram ordering bot.",
                "is_valid_demand": True,
            },
            {
                "category": "telegram_bot",
                "budget_min": 300,
                "budget_max": 500,
                "urgency": "high",
                "client_intent": "outsource",
                "is_valid_demand": True,
            },
        ),
        (
            {
                "source": "forum",
                "title": "Excel tracker needed",
                "text": "I need an Excel sheet with formulas and dashboard for monthly inventory. Can pay $100.",
                "url": "https://example.com/excel",
            },
            {
                "category": "spreadsheet",
                "budget_min": 100,
                "budget_max": 100,
                "urgency": "medium",
                "client_intent": "buy",
                "summary": "Client needs an Excel inventory dashboard.",
                "is_valid_demand": True,
            },
            {
                "category": "spreadsheet",
                "budget_min": 100,
                "budget_max": 100,
                "urgency": "medium",
                "client_intent": "buy",
                "is_valid_demand": True,
            },
        ),
        (
            {
                "source": "reddit",
                "title": "Random thought",
                "text": "The internet feels weird today. Anyway, what are you all eating?",
                "url": "https://example.com/noise",
            },
            {
                "category": None,
                "budget_min": None,
                "budget_max": None,
                "urgency": "unknown",
                "client_intent": "none",
                "summary": "No concrete digital service demand.",
                "is_valid_demand": False,
            },
            {
                "category": None,
                "budget_min": None,
                "budget_max": None,
                "urgency": "unknown",
                "client_intent": "none",
                "is_valid_demand": False,
            },
        ),
        (
            {
                "source": "linkedin",
                "title": "Hiring Python developer",
                "text": "We are hiring a full-time Python developer for our internal automation team.",
                "url": "https://example.com/job",
            },
            {
                "category": "other",
                "budget_min": None,
                "budget_max": None,
                "urgency": "unknown",
                "client_intent": "hire_employee",
                "summary": "This is a job vacancy, not a project demand.",
                "is_valid_demand": False,
            },
            {
                "category": "other",
                "budget_min": None,
                "budget_max": None,
                "urgency": "unknown",
                "client_intent": "hire_employee",
                "is_valid_demand": False,
            },
        ),
        (
            {
                "source": "facebook",
                "title": "I build websites",
                "text": "I create landing pages, chatbots, and automations for small businesses. DM me for rates.",
                "url": "https://example.com/ad",
            },
            {
                "category": "other",
                "budget_min": None,
                "budget_max": None,
                "urgency": "unknown",
                "client_intent": "sell",
                "summary": "Author advertises digital services.",
                "is_valid_demand": False,
            },
            {
                "category": "other",
                "budget_min": None,
                "budget_max": None,
                "urgency": "unknown",
                "client_intent": "sell",
                "is_valid_demand": False,
            },
        ),
    ],
)
def test_demand_agent_classifies_examples(raw_item, classification, expected) -> None:
    agent = DemandAgent(openai_client=FakeOpenAIClient([classification]))

    demand = agent.classify(**raw_item)

    assert demand.source == raw_item["source"]
    assert demand.title == raw_item["title"]
    assert demand.description == raw_item["text"]
    assert demand.url == raw_item["url"]
    assert demand.category == expected["category"]
    assert demand.budget_min == expected["budget_min"]
    assert demand.budget_max == expected["budget_max"]
    assert demand.urgency == expected["urgency"]
    assert demand.client_intent == expected["client_intent"]
    assert demand.is_valid_demand is expected["is_valid_demand"]


def test_demand_agent_collects_raw_items() -> None:
    agent = DemandAgent(
        openai_client=FakeOpenAIClient(
            [
                {
                    "category": "telegram_bot",
                    "budget_min": 200,
                    "budget_max": 400,
                    "urgency": "medium",
                    "client_intent": "outsource",
                    "summary": "Client needs a bot.",
                    "is_valid_demand": True,
                }
            ]
        )
    )

    items = agent.collect(
        [
            {
                "source": "telegram",
                "title": "Bot needed",
                "text": "Need a Telegram bot.",
                "url": "https://example.com",
            }
        ]
    )

    assert len(items) == 1
    assert items[0].is_valid_demand is True
