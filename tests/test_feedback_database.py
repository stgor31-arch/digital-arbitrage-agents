from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.base import Base
from app.services.database import (
    create_deal_match,
    create_demand_item,
    create_supply_item,
    save_deal_feedback,
)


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


def test_save_deal_feedback(db_session: Session) -> None:
    demand = create_demand_item(
        db_session,
        source="reddit",
        title="Need bot",
    )
    supply = create_supply_item(
        db_session,
        source="marketplace",
        title="Bot template",
    )
    deal = create_deal_match(
        db_session,
        demand_item_id=demand.id,
        supply_item_id=supply.id,
        title="Need bot -> Bot template",
    )

    updated = save_deal_feedback(
        db_session,
        deal_id=deal.id,
        user_feedback="prepare_reply",
    )

    assert updated.user_feedback == "prepare_reply"
    assert db_session.get(type(deal), deal.id).user_feedback == "prepare_reply"


def test_save_deal_feedback_raises_for_unknown_deal(db_session: Session) -> None:
    with pytest.raises(ValueError):
        save_deal_feedback(
            db_session,
            deal_id=999,
            user_feedback="reject",
        )
