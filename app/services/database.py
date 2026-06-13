from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.models.base import Base
from app.models.deal_match import DealMatch
from app.models.demand_item import DemandItem
from app.models.raw_demand_result import RawDemandResult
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
    _ensure_sqlite_columns()


def _ensure_sqlite_columns() -> None:
    if not settings.database_url.startswith("sqlite"):
        return

    with engine.begin() as connection:
        deal_columns = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info(deal_matches)")).all()
        }
        if "fit_score" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN fit_score FLOAT"))
        if "complexity_score" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN complexity_score FLOAT"))
        if "risk_score" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN risk_score FLOAT"))
        if "final_score" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN final_score FLOAT"))
        if "recommendation" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN recommendation VARCHAR(50)"))
        if "why" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN why TEXT"))
        if "questions_to_client" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN questions_to_client TEXT"))
        if "questions_to_supplier" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN questions_to_supplier TEXT"))
        if "user_feedback" not in deal_columns:
            connection.execute(
                text("ALTER TABLE deal_matches ADD COLUMN user_feedback VARCHAR(50)")
            )
        if "rejection_reason" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN rejection_reason TEXT"))
        if "prepared_client_reply" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN prepared_client_reply TEXT"))
        if "weight_boost" not in deal_columns:
            connection.execute(text("ALTER TABLE deal_matches ADD COLUMN weight_boost FLOAT"))

        demand_columns = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info(demand_items)")).all()
        }
        if "urgency" not in demand_columns:
            connection.execute(text("ALTER TABLE demand_items ADD COLUMN urgency VARCHAR(50)"))
        if "client_intent" not in demand_columns:
            connection.execute(text("ALTER TABLE demand_items ADD COLUMN client_intent VARCHAR(120)"))
        if "summary" not in demand_columns:
            connection.execute(text("ALTER TABLE demand_items ADD COLUMN summary TEXT"))
        if "reason" not in demand_columns:
            connection.execute(text("ALTER TABLE demand_items ADD COLUMN reason TEXT"))
        if "is_valid_demand" not in demand_columns:
            connection.execute(text("ALTER TABLE demand_items ADD COLUMN is_valid_demand BOOLEAN"))

        supply_columns = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info(supply_items)")).all()
        }
        if "price" not in supply_columns:
            connection.execute(text("ALTER TABLE supply_items ADD COLUMN price FLOAT"))
        if "delivery_time" not in supply_columns:
            connection.execute(text("ALTER TABLE supply_items ADD COLUMN delivery_time VARCHAR(120)"))
        if "seller_rating" not in supply_columns:
            connection.execute(text("ALTER TABLE supply_items ADD COLUMN seller_rating FLOAT"))
        if "solution_type" not in supply_columns:
            connection.execute(text("ALTER TABLE supply_items ADD COLUMN solution_type VARCHAR(80)"))
        if "summary" not in supply_columns:
            connection.execute(text("ALTER TABLE supply_items ADD COLUMN summary TEXT"))
        if "risk_notes" not in supply_columns:
            connection.execute(text("ALTER TABLE supply_items ADD COLUMN risk_notes TEXT"))
        if "is_valid_supply" not in supply_columns:
            connection.execute(text("ALTER TABLE supply_items ADD COLUMN is_valid_supply BOOLEAN"))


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
    reason: str | None = None,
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
        reason=reason,
        is_valid_demand=is_valid_demand,
        url=url,
        is_processed=is_processed,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def create_raw_demand_result(
    db: Session,
    *,
    source: str,
    keyword: str,
    title: str,
    description: str | None = None,
    url: str | None = None,
    budget_min: float | None = None,
    budget_max: float | None = None,
) -> RawDemandResult:
    item = RawDemandResult(
        source=source,
        keyword=keyword,
        title=title,
        description=description,
        url=url,
        budget_min=budget_min,
        budget_max=budget_max,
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
    risk_notes: str | None = None,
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
        risk_notes=risk_notes,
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
    why: str | None = None,
    questions_to_client: str | None = None,
    questions_to_supplier: str | None = None,
    user_feedback: str | None = None,
    rejection_reason: str | None = None,
    prepared_client_reply: str | None = None,
    weight_boost: float = 0.0,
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
        why=why,
        questions_to_client=questions_to_client,
        questions_to_supplier=questions_to_supplier,
        user_feedback=user_feedback,
        rejection_reason=rejection_reason,
        prepared_client_reply=prepared_client_reply,
        weight_boost=weight_boost,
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


def save_deal_feedback(db: Session, *, deal_id: int, user_feedback: str) -> DealMatch:
    deal = db.query(DealMatch).filter(DealMatch.id == deal_id).one_or_none()
    if deal is None:
        raise ValueError(f"DealMatch not found: {deal_id}")

    deal.user_feedback = user_feedback
    db.commit()
    db.refresh(deal)
    return deal
