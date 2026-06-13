from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DealMatch(Base):
    __tablename__ = "deal_matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    demand_item_id: Mapped[int] = mapped_column(ForeignKey("demand_items.id"))
    supply_item_id: Mapped[int] = mapped_column(ForeignKey("supply_items.id"))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    analysis: Mapped[Optional[str]] = mapped_column(Text)
    expected_revenue: Mapped[Optional[float]] = mapped_column(Float)
    expected_cost: Mapped[Optional[float]] = mapped_column(Float)
    expected_margin: Mapped[Optional[float]] = mapped_column(Float)
    fit_score: Mapped[float] = mapped_column(Float, default=0.0)
    complexity_score: Mapped[float] = mapped_column(Float, default=0.0)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    final_score: Mapped[float] = mapped_column(Float, default=0.0)
    recommendation: Mapped[str] = mapped_column(String(50), default="reject")
    why: Mapped[Optional[str]] = mapped_column(Text)
    questions_to_client: Mapped[Optional[str]] = mapped_column(Text)
    questions_to_supplier: Mapped[Optional[str]] = mapped_column(Text)
    user_feedback: Mapped[Optional[str]] = mapped_column(String(50), index=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text)
    prepared_client_reply: Mapped[Optional[str]] = mapped_column(Text)
    weight_boost: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(50), default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
