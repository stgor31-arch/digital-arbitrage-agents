from apscheduler.schedulers.background import BackgroundScheduler

from app.agents import (
    DealAnalyzerAgent,
    DemandAgent,
    SalesAssistantAgent,
    SupplyAgent,
)
from app.services.telegram import TelegramBotService


def run_daily_scan() -> str:
    demand_items = DemandAgent().collect()
    supply_items = SupplyAgent().collect()
    deal_matches = DealAnalyzerAgent().analyze(demand_items, supply_items)
    summary = SalesAssistantAgent().prepare_summary(deal_matches)
    TelegramBotService().send_daily_report(deal_matches)
    return summary


def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(run_daily_scan, "cron", hour=9, minute=0, id="daily_scan")
    return scheduler
