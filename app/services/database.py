from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.base import Base
from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.supply_item import SupplyItem
from app.services.config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_demand_item(
    db: Session,
    *,
    source: str,
    title: str,
    description: str | None = None,
    category: str | None = None,
    budget_min: float | None = None,
    budget_max: float | None = None,
    urgency: str | None = None,
    client_intent: str | None = None,
    summary: str | None = None,
    is_valid_demand: bool = False,
    url: str | None = None,
    is_processed: bool = False,
) -> DemandItem:
    item = DemandItem(
        source=source,
        title=title,
        description=description,
        category=category,
        budget_min=budget_min,
        budget_max=budget_max,
        urgency=urgency,
        client_intent=client_intent,
        summary=summary,
        is_valid_demand=is_valid_demand,
        url=url,
        is_processed=is_processed,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def create_supply_item(
    db: Session,
    *,
    source: str,
    title: str,
    description: str | None = None,
    category: str | None = None,
    price: float | None = None,
    cost_min: float | None = None,
    cost_max: float | None = None,
    delivery_time: str | None = None,
    seller_rating: float | None = None,
    solution_type: str | None = None,
    summary: str | None = None,
    is_valid_supply: bool = False,
    url: str | None = None,
    is_processed: bool = False,
) -> SupplyItem:
    item = SupplyItem(
        source=source,
        title=title,
        description=description,
        category=category,
        price=price,
        cost_min=cost_min,
        cost_max=cost_max,
        delivery_time=delivery_time,
        seller_rating=seller_rating,
        solution_type=solution_type,
        summary=summary,
        is_valid_supply=is_valid_supply,
        url=url,
        is_processed=is_processed,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def create_deal_match(
    db: Session,
    *,
    demand_item_id: int,
    supply_item_id: int,
    title: str,
    analysis: str | None = None,
    expected_revenue: float | None = None,
    expected_cost: float | None = None,
    expected_margin: float | None = None,
    fit_score: float = 0.0,
    complexity_score: float = 0.0,
    risk_score: float = 0.0,
    final_score: float = 0.0,
    recommendation: str = "reject",
    score: float = 0.0,
    status: str = "new",
) -> DealMatch:
    item = DealMatch(
        demand_item_id=demand_item_id,
        supply_item_id=supply_item_id,
        title=title,
        analysis=analysis,
        expected_revenue=expected_revenue,
        expected_cost=expected_cost,
        expected_margin=expected_margin,
        fit_score=fit_score,
        complexity_score=complexity_score,
        risk_score=risk_score,
        final_score=final_score,
        recommendation=recommendation,
        score=score,
        status=status,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def get_unprocessed_demands(db: Session, *, limit: int = 100) -> list[DemandItem]:
    return (
        db.query(DemandItem)
        .filter(DemandItem.is_processed.is_(False))
        .order_by(DemandItem.created_at.asc(), DemandItem.id.asc())
        .limit(limit)
        .all()
    )


def get_unprocessed_supplies(db: Session, *, limit: int = 100) -> list[SupplyItem]:
    return (
        db.query(SupplyItem)
        .filter(SupplyItem.is_processed.is_(False))
        .order_by(SupplyItem.created_at.asc(), SupplyItem.id.asc())
        .limit(limit)
        .all()
    )


def get_top_deals(db: Session, *, limit: int = 10) -> list[DealMatch]:
    return (
        db.query(DealMatch)
        .order_by(
            DealMatch.score.desc(),
            DealMatch.final_score.desc(),
            DealMatch.expected_margin.desc().nullslast(),
            DealMatch.created_at.desc(),
        )
        .limit(limit)
        .all()
    )
