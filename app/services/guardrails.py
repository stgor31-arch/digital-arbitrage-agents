from __future__ import annotations

from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem

PROHIBITED_CATEGORIES = {
    "adult",
    "gambling",
    "crypto_scam",
    "counterfeit",
    "malware",
    "phishing",
    "spam",
    "weapons",
}

HIGH_RISK_THRESHOLD = 85
LOW_FIT_THRESHOLD = 35
LOW_FINAL_SCORE_THRESHOLD = 35


def check_for_prohibited_categories(
    demand_item: DemandItem,
    supply_item: SupplyItem,
) -> list[str]:
    categories = {
        _normalize_category(demand_item.category),
        _normalize_category(supply_item.category),
    }
    violations = categories.intersection(PROHIBITED_CATEGORIES)
    return [f"prohibited_category:{category}" for category in sorted(violations)]


def check_for_low_quality_deal(deal_match: DealMatch) -> list[str]:
    reasons = []
    if deal_match.fit_score < LOW_FIT_THRESHOLD:
        reasons.append("low_fit_score")
    if deal_match.final_score < LOW_FINAL_SCORE_THRESHOLD:
        reasons.append("low_final_score")
    if deal_match.expected_margin is not None and deal_match.expected_margin <= 0:
        reasons.append("non_positive_margin")
    return reasons


def check_for_license_risk(
    deal_match: DealMatch,
    supply_item: SupplyItem,
) -> list[str]:
    text = " ".join(
        value or ""
        for value in [
            supply_item.title,
            supply_item.description,
            supply_item.summary,
            deal_match.analysis,
        ]
    ).lower()
    reasons = []

    if supply_item.solution_type == "open_source_code" and not any(
        keyword in text for keyword in ["mit", "apache", "bsd", "license", "licensed"]
    ):
        reasons.append("open_source_license_unclear")
    if any(keyword in text for keyword in ["nulled", "cracked", "pirated"]):
        reasons.append("piracy_license_risk")

    return reasons


def check_for_missing_budget(demand_item: DemandItem) -> list[str]:
    if demand_item.budget_min is None and demand_item.budget_max is None:
        return ["missing_budget"]
    return []


def check_for_auto_action_block(deal_match: DealMatch) -> list[str]:
    if deal_match.risk_score >= HIGH_RISK_THRESHOLD:
        return ["high_risk_score"]
    if deal_match.complexity_score >= HIGH_RISK_THRESHOLD:
        return ["high_complexity_score"]
    return []


def apply_guardrails(
    deal_match: DealMatch,
    demand_item: DemandItem,
    supply_item: SupplyItem,
) -> list[str]:
    reasons = []
    reasons.extend(check_for_prohibited_categories(demand_item, supply_item))
    reasons.extend(check_for_low_quality_deal(deal_match))
    reasons.extend(check_for_license_risk(deal_match, supply_item))
    reasons.extend(check_for_missing_budget(demand_item))
    reasons.extend(check_for_auto_action_block(deal_match))

    if reasons:
        deal_match.status = "rejected_by_guardrails"
        deal_match.recommendation = "reject"
        deal_match.analysis = _append_guardrail_reasons(deal_match.analysis, reasons)

    return reasons


def _normalize_category(category: str | None) -> str:
    return (category or "").strip().lower().replace("-", "_").replace(" ", "_")


def _append_guardrail_reasons(analysis: str | None, reasons: list[str]) -> str:
    guardrail_note = f"Guardrails rejected this deal: {', '.join(reasons)}."
    if not analysis:
        return guardrail_note
    return f"{analysis}\n\n{guardrail_note}"
