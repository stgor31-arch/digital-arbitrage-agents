import json
from types import SimpleNamespace

from app.agents.sales_assistant_agent import SalesAssistantAgent
from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem


class FakeOpenAIClient:
    def __init__(self, responses: list[dict]) -> None:
        self.responses = responses
        self.last_request = None
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create_completion)
        )

    def _create_completion(self, **kwargs):
        self.last_request = kwargs
        response = self.responses.pop(0)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=json.dumps(response))
                )
            ]
        )


def make_deal() -> DealMatch:
    return DealMatch(
        id=100,
        demand_item_id=1,
        supply_item_id=10,
        title="Need Telegram bot -> Telegram bot template",
        analysis="Direct match with moderate customization.",
        expected_revenue=1000,
        expected_cost=150,
        expected_margin=850,
        fit_score=90,
        complexity_score=25,
        risk_score=20,
        final_score=86,
        recommendation="excellent",
        score=86,
    )


def make_demand() -> DemandItem:
    return DemandItem(
        id=1,
        source="upwork",
        title="Need Telegram bot for orders",
        description="Need a Telegram bot for cafe orders and payment links.",
        category="telegram_bot",
        budget_min=700,
        budget_max=1000,
        urgency="high",
        client_intent="outsource",
        summary="Client needs a Telegram ordering bot.",
        is_valid_demand=True,
        url="https://example.com/demand",
    )


def make_supply() -> SupplyItem:
    return SupplyItem(
        id=10,
        source="gumroad",
        title="Telegram ordering bot template",
        description="Ready template with admin panel and order flow.",
        category="telegram_bot",
        price=150,
        cost_min=150,
        cost_max=150,
        delivery_time="instant",
        seller_rating=4.8,
        solution_type="ready_template",
        summary="Ready Telegram order bot template.",
        is_valid_supply=True,
        url="https://example.com/supply",
    )


def test_sales_assistant_prepares_deal_materials() -> None:
    response = {
        "client_reply": "Thanks for the details. I can review a Telegram bot option and confirm scope before proposing next steps.",
        "clarifying_questions": [
            "Which payment provider should the bot use?",
            "Do you already have the menu data prepared?",
            "What deadline are you targeting?",
        ],
        "supplier_message": "Can this template support cafe orders, payment links, and basic customization? Please confirm licensing and final price.",
        "deal_plan": [
            "Confirm client requirements and acceptance criteria.",
            "Verify template features, license, and customization limits.",
            "Estimate setup effort before quoting the client.",
        ],
    }
    fake_client = FakeOpenAIClient([response])
    agent = SalesAssistantAgent(openai_client=fake_client)

    materials = agent.prepare_deal_materials(
        deal_match=make_deal(),
        demand_item=make_demand(),
        supply_item=make_supply(),
    )

    assert materials == response
    assert len(materials["clarifying_questions"]) == 3
    assert len(materials["deal_plan"]) == 3
    assert "guarantee" not in materials["client_reply"].lower()


def test_sales_assistant_sends_relevant_payload_to_openai() -> None:
    fake_client = FakeOpenAIClient(
        [
            {
                "client_reply": "Short reply.",
                "clarifying_questions": ["What is the required scope?"],
                "supplier_message": "Can you confirm the scope?",
                "deal_plan": ["Validate requirements."],
            }
        ]
    )
    agent = SalesAssistantAgent(openai_client=fake_client)

    agent.prepare_deal_materials(
        deal_match=make_deal(),
        demand_item=make_demand(),
        supply_item=make_supply(),
    )

    request = fake_client.last_request
    assert request["response_format"] == {"type": "json_object"}
    assert request["temperature"] == 0.2

    payload = json.loads(request["messages"][1]["content"])
    assert payload["deal_match"]["recommendation"] == "excellent"
    assert payload["demand"]["category"] == "telegram_bot"
    assert payload["supply"]["solution_type"] == "ready_template"


def test_sales_assistant_summary_still_handles_empty_and_non_empty_deals() -> None:
    agent = SalesAssistantAgent(
        openai_client=FakeOpenAIClient([])
    )

    assert agent.prepare_summary([]) == "No promising digital arbitrage deals found today."
    assert agent.prepare_summary([make_deal()]) == "Need Telegram bot -> Telegram bot template"
