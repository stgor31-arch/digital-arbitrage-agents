from __future__ import annotations

from app.services.database import SessionLocal, get_top_deals, init_db
from app.services.telegram import TelegramBotService


def send_sample_report(limit: int = 10) -> int:
    init_db()
    with SessionLocal() as db:
        deals = get_top_deals(db, limit=limit)

    TelegramBotService().send_daily_report(deals)
    return len(deals)


def main() -> None:
    sent_count = send_sample_report()
    print(f"Sent Telegram sample report with {sent_count} deal(s).")


if __name__ == "__main__":
    main()
