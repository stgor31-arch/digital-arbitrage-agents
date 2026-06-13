import json
from types import SimpleNamespace

from app.agents.deal_analyzer_agent import DealAnalyzerAgent
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem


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


def make_demand(**overrides) -> DemandItem:
    defaults = {
        "id": 1,
        "source": "upwork",
        "title": "Need Telegram bot",
        "description": "Need a Telegram bot for orders.",
        "category": "telegram_bot",
        "budget_min": 500,
        "budget_max": 1000,
        "urgency": "high",
        "client_intent": "outsource",
        "summary": "Client needs an order bot.",
        "is_valid_demand": True,
    }
    defaults.update(overrides)
    return DemandItem(**defaults)


def make_supply(**overrides) -> SupplyItem:
    defaults = {
        "id": 10,
        "source": "gumroad",
        "title": "Telegram bot template",
        "description": "Ready Telegram bot template.",
        "category": "telegram_bot",
        "price": 100,
        "cost_min": 100,
        "cost_max": 100,
        "delivery_time": "instant",
        "seller_rating": 4.8,
        "solution_type": "ready_template",
        "summary": "Ready bot template.",
        "is_valid_supply": True,
    }
    defaults.update(overrides)
    return SupplyItem(**defaults)


def test_deal_analyzer_creates_excellent_match() -> None:
    agent = DealAnalyzerAgent(
        openai_client=FakeOpenAIClient(
            [
                {
                    "fit_score": 95,
                    "estimated_margin": 900,
                    "complexity_score": 10,
                    "risk_score": 10,
                    "final_score": 90,
                    "recommendation": "excellent",
                    "why": "Direct match with strong margin.",
                    "questions_to_client": ["Which payment provider is required?"],
                    "questions_to_supplier": ["Can the template be customized?"],
                }
            ]
        )
    )

    matches = agent.analyze(make_demand(), [make_supply()])

    assert len(matches) == 1
    assert matches[0].demand_item_id == 1
    assert matches[0].supply_item_id == 10
    assert matches[0].fit_score == 95
    assert matches[0].expected_margin == 900
    assert matches[0].complexity_score == 10
    assert matches[0].risk_score == 10
    assert matches[0].final_score == 90
    assert matches[0].score == matches[0].final_score
    assert matches[0].recommendation == "excellent"
    assert matches[0].why == "Direct match with strong margin."
    assert matches[0].questions_to_client == '["Which payment provider is required?"]'
    assert matches[0].questions_to_supplier == '["Can the template be customized?"]'


def test_deal_analyzer_penalizes_category_mismatch() -> None:
    agent = DealAnalyzerAgent(
        openai_client=FakeOpenAIClient(
            [
                {
                    "fit_score": 80,
                    "estimated_margin": 800,
                    "complexity_score": 20,
                    "risk_score": 20,
                    "analysis": "Possible but category mismatch.",
                }
            ]
        )
    )

    matches = agent.analyze(
        make_demand(category="telegram_bot"),
        [make_supply(category="spreadsheet")],
    )

    assert len(matches) == 1
    assert matches[0].final_score < 70
    assert matches[0].recommendation in {"maybe", "reject"}


def test_deal_analyzer_sorts_best_matches_first() -> None:
    agent = DealAnalyzerAgent(
        openai_client=FakeOpenAIClient(
            [
                {
                    "fit_score": 55,
                    "estimated_margin": 100,
                    "complexity_score": 50,
                    "risk_score": 50,
                    "analysis": "Weak option.",
                },
                {
                    "fit_score": 95,
                    "estimated_margin": 850,
                    "complexity_score": 10,
                    "risk_score": 10,
                    "analysis": "Best option.",
                },
            ]
        )
    )

    matches = agent.analyze(
        make_demand(),
        [
            make_supply(id=10, title="Custom service", price=900),
            make_supply(id=11, title="Ready template", price=150),
        ],
    )

    assert [match.supply_item_id for match in matches] == [11, 10]
    assert matches[0].recommendation == "excellent"


def test_deal_analyzer_skips_invalid_inputs() -> None:
    agent = DealAnalyzerAgent(openai_client=FakeOpenAIClient([]))

    assert agent.analyze(make_demand(is_valid_demand=False), [make_supply()]) == []
    assert agent.analyze(make_demand(), [make_supply(is_valid_supply=False)]) == []


def test_deal_analyzer_recommendation_thresholds() -> None:
    assert DealAnalyzerAgent.recommend(90) == "excellent"
    assert DealAnalyzerAgent.recommend(75) == "good"
    assert DealAnalyzerAgent.recommend(55) == "maybe"
    assert DealAnalyzerAgent.recommend(40) == "reject"
