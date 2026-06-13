from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.guardrails import (
    apply_guardrails,
    check_for_auto_action_block,
    check_for_prohibited_categories,
)


def make_demand(**overrides) -> DemandItem:
    defaults = {
        "id": 1,
        "source": "forum",
        "title": "Need automation",
        "description": "Need a digital automation.",
        "category": "ai_automation",
        "budget_min": 500,
        "budget_max": 1000,
        "is_valid_demand": True,
    }
    defaults.update(overrides)
    return DemandItem(**defaults)


def make_supply(**overrides) -> SupplyItem:
    defaults = {
        "id": 2,
        "source": "marketplace",
        "title": "Automation template",
        "description": "Ready automation template.",
        "category": "ai_automation",
        "price": 100,
        "solution_type": "ready_template",
        "is_valid_supply": True,
    }
    defaults.update(overrides)
    return SupplyItem(**defaults)


def make_deal(**overrides) -> DealMatch:
    defaults = {
        "id": 3,
        "demand_item_id": 1,
        "supply_item_id": 2,
        "title": "Need automation -> Automation template",
        "analysis": "Reasonable fit.",
        "expected_revenue": 1000,
        "expected_cost": 100,
        "expected_margin": 900,
        "fit_score": 90,
        "complexity_score": 20,
        "risk_score": 20,
        "final_score": 85,
        "recommendation": "excellent",
        "status": "new",
    }
    defaults.update(overrides)
    return DealMatch(**defaults)


def test_check_for_prohibited_categories() -> None:
    reasons = check_for_prohibited_categories(
        make_demand(category="gambling"),
        make_supply(category="ai_automation"),
    )

    assert reasons == ["prohibited_category:gambling"]


def test_apply_guardrails_rejects_prohibited_category() -> None:
    deal = make_deal()

    reasons = apply_guardrails(
        deal,
        make_demand(category="adult"),
        make_supply(category="ai_automation"),
    )

    assert "prohibited_category:adult" in reasons
    assert deal.status == "rejected_by_guardrails"
    assert deal.recommendation == "reject"
    assert "Guardrails rejected this deal" in deal.analysis


def test_check_for_auto_action_block_high_risk() -> None:
    reasons = check_for_auto_action_block(make_deal(risk_score=92))

    assert reasons == ["high_risk_score"]


def test_apply_guardrails_rejects_high_risk_deal() -> None:
    deal = make_deal(risk_score=95)

    reasons = apply_guardrails(
        deal,
        make_demand(),
        make_supply(),
    )

    assert "high_risk_score" in reasons
    assert deal.status == "rejected_by_guardrails"
    assert deal.recommendation == "reject"
