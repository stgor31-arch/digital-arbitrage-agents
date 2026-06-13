from app.models.deal_match import DealMatch
from app.scripts import send_sample_report


def test_send_sample_report_sends_top_deals(monkeypatch) -> None:
    sent = {}

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return None

    class FakeTelegramBotService:
        def send_daily_report(self, deals):
            sent["deals"] = deals

    deals = [
        DealMatch(
            id=1,
            demand_item_id=10,
            supply_item_id=20,
            title="Deal",
            final_score=80,
        )
    ]

    monkeypatch.setattr(send_sample_report, "init_db", lambda: None)
    monkeypatch.setattr(send_sample_report, "SessionLocal", lambda: FakeSession())
    monkeypatch.setattr(send_sample_report, "get_top_deals", lambda db, limit: deals)
    monkeypatch.setattr(send_sample_report, "TelegramBotService", FakeTelegramBotService)

    sent_count = send_sample_report.send_sample_report(limit=5)

    assert sent_count == 1
    assert sent["deals"] == deals
