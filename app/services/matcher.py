from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.agents.deal_analyzer_agent import DealAnalyzerAgent
from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.database import create_deal_match, get_top_deals
from app.services.telegram import TelegramBotService

logger = logging.getLogger(__name__)

RELATED_CATEGORIES = {
    "telegram_bot": {"ai_automation", "parser", "no_code"},
    "spreadsheet": {"ai_automation", "no_code"},
    "website": {"design", "no_code"},
    "ai_automation": {"telegram_bot", "parser", "spreadsheet", "no_code"},
    "parser": {"ai_automation", "telegram_bot"},
    "presentation": {"design", "no_code"},
    "no_code": {"website", "spreadsheet", "telegram_bot", "ai_automation", "presentation"},
    "design": {"website", "presentation"},
}

CATEGORY_ALIASES = {
    "автоматизация": "ai_automation",
    "автоматизации": "ai_automation",
    "бот": "telegram_bot",
    "telegram_бот": "telegram_bot",
    "телеграм_бот": "telegram_bot",
    "парсер": "parser",
    "парсинг": "parser",
    "таблица": "spreadsheet",
    "таблица_excel": "spreadsheet",
    "excel": "spreadsheet",
    "сайт": "website",
    "презентация": "presentation",
    "шаблон": "no_code",
    "no_code": "no_code",
}


def match_and_save_deals(
    db: Session,
    *,
    deal_analyzer: DealAnalyzerAgent | None = None,
    telegram: TelegramBotService | None = None,
    min_final_score: float = 60,
    top_limit: int = 10,
) -> list[DealMatch]:
    demand_items = _get_valid_demands(db)
    supply_items = _get_valid_supplies(db)
    analyzer = deal_analyzer or DealAnalyzerAgent()
    saved_deals: list[DealMatch] = []

    logger.info(
        "Matcher started demand_count=%s supply_count=%s min_final_score=%s",
        len(demand_items),
        len(supply_items),
        min_final_score,
    )

    for demand in demand_items:
        candidate_supplies = find_candidate_supplies(demand, supply_items)
        if not candidate_supplies:
            logger.info("No candidate supplies for demand_id=%s", demand.id)
            continue

        analyzed_deals = analyzer.analyze(demand, candidate_supplies)
        for deal in analyzed_deals:
            if deal.final_score <= min_final_score:
                continue
            saved_deals.append(_save_deal(db, deal))

    top_deals = get_top_deals(db, limit=top_limit)
    (telegram or TelegramBotService()).send_daily_report(top_deals)
    logger.info("Matcher finished saved_count=%s top_count=%s", len(saved_deals), len(top_deals))
    return saved_deals


def find_candidate_supplies(
    demand_item: DemandItem,
    supply_items: list[SupplyItem],
) -> list[SupplyItem]:
    return [
        supply
        for supply in supply_items
        if is_same_or_close_category(demand_item.category, supply.category)
    ]


def is_same_or_close_category(
    demand_category: str | None,
    supply_category: str | None,
) -> bool:
    demand = _normalize_category(demand_category)
    supply = _normalize_category(supply_category)
    if not demand or not supply:
        return False
    if demand == supply:
        return True
    return supply in RELATED_CATEGORIES.get(demand, set())


def _get_valid_demands(db: Session) -> list[DemandItem]:
    return (
        db.query(DemandItem)
        .filter(DemandItem.is_valid_demand.is_(True))
        .order_by(DemandItem.created_at.asc(), DemandItem.id.asc())
        .all()
    )


def _get_valid_supplies(db: Session) -> list[SupplyItem]:
    return (
        db.query(SupplyItem)
        .filter(SupplyItem.is_valid_supply.is_(True))
        .order_by(SupplyItem.created_at.asc(), SupplyItem.id.asc())
        .all()
    )


def _save_deal(db: Session, deal: DealMatch) -> DealMatch:
    return create_deal_match(
        db,
        demand_item_id=deal.demand_item_id,
        supply_item_id=deal.supply_item_id,
        title=deal.title,
        analysis=deal.analysis,
        expected_revenue=deal.expected_revenue,
        expected_cost=deal.expected_cost,
        expected_margin=deal.expected_margin,
        fit_score=deal.fit_score,
        complexity_score=deal.complexity_score,
        risk_score=deal.risk_score,
        final_score=deal.final_score,
        recommendation=deal.recommendation,
        why=deal.why,
        questions_to_client=deal.questions_to_client,
        questions_to_supplier=deal.questions_to_supplier,
        user_feedback=deal.user_feedback,
        score=deal.score,
        status=deal.status,
    )


def _normalize_category(category: str | None) -> str:
    normalized = (category or "").strip().lower().replace("-", "_").replace(" ", "_")
    return CATEGORY_ALIASES.get(normalized, normalized)
