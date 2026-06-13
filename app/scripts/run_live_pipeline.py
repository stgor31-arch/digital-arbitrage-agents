from __future__ import annotations

import argparse
import logging

from app.agents.deal_analyzer_agent import DealAnalyzerAgent
from app.agents.demand_agent import DemandAgent
from app.collectors.marketplace_demand import (
    AvitoDemandCollector,
    DEFAULT_DEMAND_KEYWORDS,
    FLRuDemandCollector,
    KworkDemandCollector,
    MarketplaceDemandCollector,
    ProfiDemandCollector,
    RawMarketplaceItem,
)
from app.collectors.supply_search import (
    CATEGORY_SUPPLY_KEYWORDS,
    GitHubSupplyCollector,
    KworkSupplyCollector,
    RawSupplyOffer,
    SupplySearchCollector,
)
from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.database import (
    SessionLocal,
    create_deal_match,
    create_demand_item,
    create_raw_demand_result,
    create_supply_item,
    init_db,
)
from app.services.matcher import find_candidate_supplies
from app.services.telegram import TelegramBotService

logger = logging.getLogger(__name__)

DEMAND_COLLECTORS = {
    "kwork": KworkDemandCollector,
    "fl": FLRuDemandCollector,
    "profi": ProfiDemandCollector,
    "avito": AvitoDemandCollector,
}

SUPPLY_COLLECTORS = {
    "kwork": KworkSupplyCollector,
    "github": GitHubSupplyCollector,
}


def run_live_pipeline(
    *,
    keywords: list[str],
    demand_sources: list[str],
    supply_sources: list[str],
    categories: list[str],
    max_demand_raw: int,
    max_supply_raw: int,
    min_final_score: float,
    top_limit: int,
    send_telegram: bool,
) -> dict[str, int]:
    init_db()
    raw_demands = _collect_raw_demands(keywords, demand_sources, max_demand_raw)
    raw_supplies = _collect_raw_supplies(categories, supply_sources, max_supply_raw)

    demand_agent = DemandAgent()
    analyzer = DealAnalyzerAgent()

    with SessionLocal() as db:
        demand_items = _classify_and_save_demands(db, raw_demands, demand_agent)
        supply_items = _save_supplies(db, raw_supplies)
        deals = _analyze_and_save_new_deals(
            db,
            demand_items=demand_items,
            supply_items=supply_items,
            analyzer=analyzer,
            min_final_score=min_final_score,
        )
        top_deals = sorted(deals, key=lambda deal: deal.final_score or 0, reverse=True)[
            :top_limit
        ]
        if send_telegram:
            TelegramBotService().send_daily_report(top_deals)

        _print_summary(
            raw_demands=raw_demands,
            raw_supplies=raw_supplies,
            demand_items=demand_items,
            supply_items=supply_items,
            deals=top_deals,
        )
        return {
            "raw_demands": len(raw_demands),
            "raw_supplies": len(raw_supplies),
            "valid_demands": len([item for item in demand_items if item.is_valid_demand]),
            "valid_supplies": len([item for item in supply_items if item.is_valid_supply]),
            "deals": len(top_deals),
        }


def _collect_raw_demands(
    keywords: list[str],
    sources: list[str],
    limit: int,
) -> list[RawMarketplaceItem]:
    items: list[RawMarketplaceItem] = []
    for source in sources:
        collector_cls = DEMAND_COLLECTORS[source]
        collector: MarketplaceDemandCollector = collector_cls(keywords=keywords)
        try:
            collected = collector.collect()
        except Exception:
            logger.exception("Demand collector failed source=%s", source)
            continue
        logger.info("Collected raw demand source=%s count=%s", source, len(collected))
        items.extend(collected)
        if len(items) >= limit:
            break
    return items[:limit]


def _collect_raw_supplies(
    categories: list[str],
    sources: list[str],
    limit: int,
) -> list[RawSupplyOffer]:
    offers: list[RawSupplyOffer] = []
    for source in sources:
        collector_cls = SUPPLY_COLLECTORS[source]
        collector: SupplySearchCollector = collector_cls(categories=categories)
        try:
            collected = collector.collect()
        except Exception:
            logger.exception("Supply collector failed source=%s", source)
            continue
        logger.info("Collected raw supply source=%s count=%s", source, len(collected))
        offers.extend(collected)
        if len(offers) >= limit:
            break
    return offers[:limit]


def _classify_and_save_demands(
    db,
    raw_items: list[RawMarketplaceItem],
    demand_agent: DemandAgent,
) -> list[DemandItem]:
    demand_items = []
    for raw_item in raw_items:
        create_raw_demand_result(
            db,
            source=raw_item.source,
            keyword=raw_item.keyword,
            title=raw_item.title,
            description=raw_item.description,
            url=raw_item.url,
            budget_min=raw_item.budget_min,
            budget_max=raw_item.budget_max,
        )
        try:
            classified = demand_agent.classify(**raw_item.to_demand_agent_payload())
        except Exception:
            logger.exception("Demand classification failed source=%s title=%s", raw_item.source, raw_item.title)
            continue
        demand_items.append(
            create_demand_item(
                db,
                source=classified.source,
                title=classified.title,
                description=classified.description,
                category=classified.category,
                budget_min=classified.budget_min,
                budget_max=classified.budget_max,
                urgency=classified.urgency,
                client_intent=classified.client_intent,
                summary=classified.summary,
                reason=classified.reason,
                is_valid_demand=classified.is_valid_demand,
                url=classified.url,
            )
        )
    return demand_items


def _save_supplies(db, raw_offers: list[RawSupplyOffer]) -> list[SupplyItem]:
    return [
        create_supply_item(
            db,
            source=offer.source,
            title=offer.title,
            description=offer.description,
            category=offer.category,
            price=offer.price,
            cost_min=offer.price,
            cost_max=offer.price,
            delivery_time=offer.delivery_time,
            seller_rating=offer.seller_rating,
            solution_type=offer.solution_type,
            summary=offer.description or offer.title,
            risk_notes=offer.risk_notes,
            is_valid_supply=True,
            url=offer.url,
        )
        for offer in raw_offers
    ]


def _analyze_and_save_new_deals(
    db,
    *,
    demand_items: list[DemandItem],
    supply_items: list[SupplyItem],
    analyzer: DealAnalyzerAgent,
    min_final_score: float,
) -> list[DealMatch]:
    saved_deals = []
    valid_supplies = [item for item in supply_items if item.is_valid_supply]
    for demand in demand_items:
        if not demand.is_valid_demand:
            continue
        candidate_supplies = find_candidate_supplies(demand, valid_supplies)
        if not candidate_supplies:
            continue
        for deal in analyzer.analyze(demand, candidate_supplies):
            if deal.final_score <= min_final_score:
                continue
            saved_deals.append(
                create_deal_match(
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
                    score=deal.score,
                    status=deal.status,
                )
            )
    return saved_deals


def _print_summary(
    *,
    raw_demands: list[RawMarketplaceItem],
    raw_supplies: list[RawSupplyOffer],
    demand_items: list[DemandItem],
    supply_items: list[SupplyItem],
    deals: list[DealMatch],
) -> None:
    print("\nLive pipeline summary")
    print("---------------------")
    print(f"Raw demands: {len(raw_demands)}")
    print(f"Raw supplies: {len(raw_supplies)}")
    print(f"Valid demands: {len([item for item in demand_items if item.is_valid_demand])}")
    print(f"Valid supplies: {len([item for item in supply_items if item.is_valid_supply])}")
    print(f"Top deals sent: {len(deals)}")
    for index, deal in enumerate(deals, start=1):
        print(f"{index}. #{deal.id} {deal.title} | score={deal.final_score:.2f}")


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run live digital arbitrage pipeline")
    parser.add_argument("--keywords", default=",".join(DEFAULT_DEMAND_KEYWORDS[:2]))
    parser.add_argument("--demand-sources", default="kwork,fl")
    parser.add_argument("--supply-sources", default="github,kwork")
    parser.add_argument("--categories", default=",".join(CATEGORY_SUPPLY_KEYWORDS.keys()))
    parser.add_argument("--max-demand-raw", type=int, default=5)
    parser.add_argument("--max-supply-raw", type=int, default=10)
    parser.add_argument("--min-final-score", type=float, default=60)
    parser.add_argument("--top-limit", type=int, default=10)
    parser.add_argument("--no-telegram", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    run_live_pipeline(
        keywords=_split_csv(args.keywords),
        demand_sources=_split_csv(args.demand_sources),
        supply_sources=_split_csv(args.supply_sources),
        categories=_split_csv(args.categories),
        max_demand_raw=args.max_demand_raw,
        max_supply_raw=args.max_supply_raw,
        min_final_score=args.min_final_score,
        top_limit=args.top_limit,
        send_telegram=not args.no_telegram,
    )


if __name__ == "__main__":
    main()
