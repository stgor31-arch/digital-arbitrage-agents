from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.base import Base
from app.services.database import create_deal_match, create_demand_item, create_supply_item
from app.services.deal_feedback import apply_telegram_feedback_action


class FakeSalesAgent:
    def prepare_deal_materials(self, *, deal_match, demand_item, supply_item):
        return {
            "client_reply": f"Extended reply for {demand_item.title}",
            "clarifying_questions": [],
            "supplier_message": "",
            "deal_plan": [],
        }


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


def seed_deal(db_session: Session, *, title: str = "Deal", category: str = "telegram_bot"):
    demand = create_demand_item(
        db_session,
        source="sample",
        title=f"Need {category}",
        category=category,
        is_valid_demand=True,
    )
    supply = create_supply_item(
        db_session,
        source="sample",
        title=f"Supply {category}",
        category=category,
        is_valid_supply=True,
    )
    return create_deal_match(
        db_session,
        demand_item_id=demand.id,
        supply_item_id=supply.id,
        title=title,
        final_score=80,
        score=80,
        recommendation="good",
    )


def test_interested_boosts_similar_deals(db_session: Session) -> None:
    first = seed_deal(db_session, title="First")
    second = seed_deal(db_session, title="Second")
    unrelated = seed_deal(db_session, title="Unrelated", category="website")

    updated = apply_telegram_feedback_action(
        db_session,
        deal_id=first.id,
        action="interested",
    )

    db_session.refresh(second)
    db_session.refresh(unrelated)
    assert updated.user_feedback == "interested"
    assert updated.weight_boost == 5
    assert updated.score == 85
    assert second.weight_boost == 5
    assert second.score == 85
    assert unrelated.weight_boost in (None, 0)
    assert unrelated.score == 80


def test_reject_saves_reason(db_session: Session) -> None:
    deal = seed_deal(db_session)

    updated = apply_telegram_feedback_action(
        db_session,
        deal_id=deal.id,
        action="reject",
    )

    assert updated.user_feedback == "reject"
    assert updated.rejection_reason == "Rejected from Telegram feedback."
    assert updated.recommendation == "reject"


def test_prepare_reply_generates_extended_client_reply(db_session: Session) -> None:
    deal = seed_deal(db_session)

    updated = apply_telegram_feedback_action(
        db_session,
        deal_id=deal.id,
        action="prepare_reply",
        sales_agent=FakeSalesAgent(),
    )

    assert updated.user_feedback == "prepare_reply"
    assert updated.prepared_client_reply == "Extended reply for Need telegram_bot"


def test_take_to_work_sets_active_status(db_session: Session) -> None:
    deal = seed_deal(db_session)

    updated = apply_telegram_feedback_action(
        db_session,
        deal_id=deal.id,
        action="take_to_work",
    )

    assert updated.user_feedback == "take_to_work"
    assert updated.status == "active"
