from __future__ import annotations

from sqlalchemy.orm import Session

from app.agents.sales_assistant_agent import SalesAssistantAgent
from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem

INTERESTED_BOOST = 5.0
REJECT_REASON = "Rejected from Telegram feedback."


def apply_telegram_feedback_action(
    db: Session,
    *,
    deal_id: int,
    action: str,
    sales_agent: SalesAssistantAgent | None = None,
) -> DealMatch:
    deal = _get_deal(db, deal_id)
    deal.user_feedback = action

    if action == "interested":
        _boost_similar_deals(db, deal)
    elif action == "reject":
        deal.rejection_reason = REJECT_REASON
        deal.recommendation = "reject"
    elif action == "prepare_reply":
        deal.prepared_client_reply = _prepare_client_reply(
            db,
            deal,
            sales_agent or SalesAssistantAgent(),
        )
    elif action == "take_to_work":
        deal.status = "active"
    else:
        raise ValueError(f"Unsupported feedback action: {action}")

    db.commit()
    db.refresh(deal)
    return deal


def _boost_similar_deals(db: Session, source_deal: DealMatch) -> None:
    demand = db.get(DemandItem, source_deal.demand_item_id)
    supply = db.get(SupplyItem, source_deal.supply_item_id)
    if demand is None or supply is None:
        source_deal.weight_boost = (source_deal.weight_boost or 0) + INTERESTED_BOOST
        source_deal.score = (source_deal.score or source_deal.final_score or 0) + INTERESTED_BOOST
        return

    similar_deals = (
        db.query(DealMatch)
        .join(DemandItem, DealMatch.demand_item_id == DemandItem.id)
        .join(SupplyItem, DealMatch.supply_item_id == SupplyItem.id)
        .filter(DemandItem.category == demand.category)
        .filter(SupplyItem.category == supply.category)
        .all()
    )

    for deal in similar_deals:
        deal.weight_boost = (deal.weight_boost or 0) + INTERESTED_BOOST
        deal.score = (deal.score or deal.final_score or 0) + INTERESTED_BOOST


def _prepare_client_reply(
    db: Session,
    deal: DealMatch,
    sales_agent: SalesAssistantAgent,
) -> str:
    demand = db.get(DemandItem, deal.demand_item_id)
    supply = db.get(SupplyItem, deal.supply_item_id)
    if demand is None or supply is None:
        raise ValueError(f"Cannot prepare reply for deal without demand/supply: {deal.id}")

    materials = sales_agent.prepare_deal_materials(
        deal_match=deal,
        demand_item=demand,
        supply_item=supply,
    )
    return materials.get("client_reply", "")


def _get_deal(db: Session, deal_id: int) -> DealMatch:
    deal = db.get(DealMatch, deal_id)
    if deal is None:
        raise ValueError(f"DealMatch not found: {deal_id}")
    return deal
