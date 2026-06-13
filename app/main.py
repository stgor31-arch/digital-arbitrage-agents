from __future__ import annotations

from fastapi import FastAPI

from app.services.database import init_db
from app.services.scheduler import create_scheduler
from app.services.telegram import TelegramBotService


app = FastAPI(
    title="Digital Arbitrage Agents",
    description="MVP for finding demand-to-supply arbitrage opportunities.",
    version="0.1.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/telegram/webhook")
def telegram_webhook(update: dict) -> dict[str, str]:
    callback_query = update.get("callback_query")
    if callback_query:
        TelegramBotService().handle_callback_query(callback_query)
    return {"status": "ok"}


@app.on_event("startup")
def startup() -> None:
    init_db()
    scheduler = create_scheduler()
    if not scheduler.running:
        scheduler.start()
    app.state.scheduler = scheduler


@app.on_event("shutdown")
def shutdown() -> None:
    scheduler = getattr(app.state, "scheduler", None)
    if scheduler and scheduler.running:
        scheduler.shutdown()
