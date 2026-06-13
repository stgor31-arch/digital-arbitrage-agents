from __future__ import annotations

import argparse
import logging
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.agents import (
    DealAnalyzerAgent,
    DemandAgent,
    SalesAssistantAgent,
    SupplyAgent,
)
from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.config import settings
from app.services.telegram import TelegramBotService

logger = logging.getLogger(__name__)


def collect_demand(demand_agent: DemandAgent | None = None) -> list[DemandItem]:
    logger.info("Pipeline step started: collect_demand")
    items = (demand_agent or DemandAgent()).collect()
    logger.info("Pipeline step finished: collect_demand count=%s", len(items))
    return items


def collect_supply(supply_agent: SupplyAgent | None = None) -> list[SupplyItem]:
    logger.info("Pipeline step started: collect_supply")
    items = (supply_agent or SupplyAgent()).collect()
    logger.info("Pipeline step finished: collect_supply count=%s", len(items))
    return items


def analyze_deals(
    demand_items: list[DemandItem],
    supply_items: list[SupplyItem],
    deal_analyzer: DealAnalyzerAgent | None = None,
) -> list[DealMatch]:
    logger.info(
        "Pipeline step started: analyze_deals demand_count=%s supply_count=%s",
        len(demand_items),
        len(supply_items),
    )
    deals = (deal_analyzer or DealAnalyzerAgent()).analyze(demand_items, supply_items)
    logger.info("Pipeline step finished: analyze_deals count=%s", len(deals))
    return deals


def generate_sales_messages(
    deal_matches: list[DealMatch],
    demand_items: list[DemandItem],
    supply_items: list[SupplyItem],
    sales_agent: SalesAssistantAgent | None = None,
) -> list[dict[str, Any]]:
    logger.info("Pipeline step started: generate_sales_messages deal_count=%s", len(deal_matches))
    agent = sales_agent or SalesAssistantAgent()
    demands_by_id = {item.id: item for item in demand_items}
    supplies_by_id = {item.id: item for item in supply_items}
    messages: list[dict[str, Any]] = []

    for deal in deal_matches:
        demand = demands_by_id.get(deal.demand_item_id)
        supply = supplies_by_id.get(deal.supply_item_id)
        if demand is None or supply is None:
            logger.warning(
                "Skipping sales message for deal_id=%s because demand or supply is missing",
                deal.id,
            )
            continue
        messages.append(
            agent.prepare_deal_materials(
                deal_match=deal,
                demand_item=demand,
                supply_item=supply,
            )
        )

    logger.info("Pipeline step finished: generate_sales_messages count=%s", len(messages))
    return messages


def send_daily_report(
    deal_matches: list[DealMatch],
    notifier: TelegramBotService | None = None,
) -> None:
    logger.info("Pipeline step started: send_daily_report deal_count=%s", len(deal_matches))
    (notifier or TelegramBotService()).send_daily_report(deal_matches)
    logger.info("Pipeline step finished: send_daily_report")


def daily_pipeline() -> dict[str, int]:
    logger.info("Daily pipeline started")
    try:
        demand_items = collect_demand()
        supply_items = collect_supply()
        deal_matches = analyze_deals(demand_items, supply_items)
        sales_messages = generate_sales_messages(deal_matches, demand_items, supply_items)
        send_daily_report(deal_matches)
    except Exception as error:
        logger.exception("Daily pipeline failed")
        try:
            TelegramBotService().send_error_report(error)
        except Exception:
            logger.exception("Failed to send Telegram error report")
        raise

    result = {
        "demand_items": len(demand_items),
        "supply_items": len(supply_items),
        "deal_matches": len(deal_matches),
        "sales_messages": len(sales_messages),
    }
    logger.info("Daily pipeline finished: %s", result)
    return result


def run_daily_scan() -> str:
    result = daily_pipeline()
    if result["deal_matches"] == 0:
        return "No promising digital arbitrage deals found today."
    return f"Daily pipeline finished with {result['deal_matches']} deal(s)."


def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        daily_pipeline,
        CronTrigger.from_crontab(settings.daily_scan_cron, timezone="UTC"),
        id="daily_pipeline",
        replace_existing=True,
    )
    return scheduler


def main() -> None:
    parser = argparse.ArgumentParser(description="Digital arbitrage scheduler")
    parser.add_argument("--run-now", action="store_true", help="Run daily pipeline immediately")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    if args.run_now:
        daily_pipeline()
        return

    scheduler = create_scheduler()
    scheduler.start()
    logger.info("Scheduler started with cron=%s", settings.daily_scan_cron)

    try:
        while True:
            import time

            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped")
        scheduler.shutdown()


if __name__ == "__main__":
    main()
