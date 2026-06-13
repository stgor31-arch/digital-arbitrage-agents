from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.base import Base
from app.models.deal_match import DealMatch
from app.services.database import (
    create_demand_item,
    create_supply_item,
)
from app.services.matcher import (
    find_candidate_supplies,
    is_same_or_close_category,
    match_and_save_deals,
)


class FakeDealAnalyzer:
    def __init__(self) -> None:
        self.calls = []

    def analyze(self, demand_item, supply_items):
        self.calls.append((demand_item, supply_items))
        return [
            DealMatch(
                demand_item_id=demand_item.id,
                supply_item_id=supply.id,
                title=f"{demand_item.title} -> {supply.title}",
                expected_revenue=demand_item.budget_max,
                expected_cost=supply.price,
                expected_margin=(demand_item.budget_max or 0) - (supply.price or 0),
                fit_score=90 if demand_item.category == supply.category else 70,
                complexity_score=20,
                risk_score=20,
                final_score=80 if demand_item.category == supply.category else 55,
                recommendation="good",
                score=80 if demand_item.category == supply.category else 55,
                status="new",
            )
            for supply in supply_items
        ]


class FakeTelegram:
    def __init__(self) -> None:
        self.sent_deals = None

    def send_daily_report(self, deals):
        self.sent_deals = deals


@pytest.fixture()
def db_session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_is_same_or_close_category() -> None:
    assert is_same_or_close_category("telegram_bot", "telegram_bot") is True
    assert is_same_or_close_category("telegram_bot", "ai_automation") is True
    assert is_same_or_close_category("telegram_bot", "website") is False
    assert is_same_or_close_category(None, "website") is False


def test_find_candidate_supplies(db_session: Session) -> None:
    demand = create_demand_item(
        db_session,
        source="sample",
        title="Need bot",
        category="telegram_bot",
        is_valid_demand=True,
    )
    same = create_supply_item(
        db_session,
        source="sample",
        title="Bot template",
        category="telegram_bot",
        is_valid_supply=True,
    )
    close = create_supply_item(
        db_session,
        source="sample",
        title="Automation script",
        category="ai_automation",
        is_valid_supply=True,
    )
    unrelated = create_supply_item(
        db_session,
        source="sample",
        title="Website template",
        category="website",
        is_valid_supply=True,
    )

    candidates = find_candidate_supplies(demand, [same, close, unrelated])

    assert [item.id for item in candidates] == [same.id, close.id]


def test_match_and_save_deals_filters_score_and_sends_top_10(db_session: Session) -> None:
    create_demand_item(
        db_session,
        source="sample",
        title="Need Telegram bot",
        category="telegram_bot",
        budget_max=1000,
        is_valid_demand=True,
    )
    create_supply_item(
        db_session,
        source="sample",
        title="Telegram bot template",
        category="telegram_bot",
        price=100,
        is_valid_supply=True,
    )
    create_supply_item(
        db_session,
        source="sample",
        title="Automation script",
        category="ai_automation",
        price=200,
        is_valid_supply=True,
    )
    create_supply_item(
        db_session,
        source="sample",
        title="Website template",
        category="website",
        price=50,
        is_valid_supply=True,
    )
    fake_analyzer = FakeDealAnalyzer()
    fake_telegram = FakeTelegram()

    saved_deals = match_and_save_deals(
        db_session,
        deal_analyzer=fake_analyzer,
        telegram=fake_telegram,
        min_final_score=60,
    )

    assert len(fake_analyzer.calls) == 1
    assert [supply.category for supply in fake_analyzer.calls[0][1]] == [
        "telegram_bot",
        "ai_automation",
    ]
    assert len(saved_deals) == 1
    assert saved_deals[0].final_score == 80
    assert saved_deals[0].title == "Need Telegram bot -> Telegram bot template"
    assert fake_telegram.sent_deals is not None
    assert len(fake_telegram.sent_deals) == 1
