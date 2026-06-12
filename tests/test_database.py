from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.base import Base
from app.services.database import (
    create_deal_match,
    create_demand_item,
    create_supply_item,
    get_top_deals,
    get_unprocessed_demands,
    get_unprocessed_supplies,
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


def test_create_and_read_unprocessed_demand(db_session: Session) -> None:
    create_demand_item(
        db_session,
        source="upwork",
        title="Need landing page",
        description="Client needs a simple landing page.",
        category="web",
        budget_min=500,
        budget_max=1000,
        url="https://example.com/demand",
    )
    create_demand_item(
        db_session,
        source="upwork",
        title="Processed demand",
        is_processed=True,
    )

    demands = get_unprocessed_demands(db_session)

    assert len(demands) == 1
    assert demands[0].title == "Need landing page"
    assert demands[0].budget_max == 1000
    assert demands[0].is_processed is False


def test_create_and_read_unprocessed_supply(db_session: Session) -> None:
    create_supply_item(
        db_session,
        source="fiverr",
        title="Landing page developer",
        description="Supplier builds landing pages.",
        category="web",
        cost_min=150,
        cost_max=300,
        url="https://example.com/supply",
    )
    create_supply_item(
        db_session,
        source="fiverr",
        title="Processed supply",
        is_processed=True,
    )

    supplies = get_unprocessed_supplies(db_session)

    assert len(supplies) == 1
    assert supplies[0].title == "Landing page developer"
    assert supplies[0].cost_min == 150
    assert supplies[0].is_processed is False


def test_create_and_read_top_deals(db_session: Session) -> None:
    demand = create_demand_item(
        db_session,
        source="reddit",
        title="Need AI chatbot",
        budget_max=2000,
    )
    supply = create_supply_item(
        db_session,
        source="marketplace",
        title="Chatbot template setup",
        cost_max=500,
    )
    low_score_deal = create_deal_match(
        db_session,
        demand_item_id=demand.id,
        supply_item_id=supply.id,
        title="Lower priority deal",
        expected_revenue=1000,
        expected_cost=400,
        expected_margin=600,
        score=0.5,
    )
    high_score_deal = create_deal_match(
        db_session,
        demand_item_id=demand.id,
        supply_item_id=supply.id,
        title="Higher priority deal",
        analysis="Strong fit and healthy margin.",
        expected_revenue=2000,
        expected_cost=500,
        expected_margin=1500,
        score=0.9,
    )

    top_deals = get_top_deals(db_session, limit=2)

    assert [deal.id for deal in top_deals] == [high_score_deal.id, low_score_deal.id]
    assert top_deals[0].title == "Higher priority deal"
    assert top_deals[0].expected_margin == 1500
