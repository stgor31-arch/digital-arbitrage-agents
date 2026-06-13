from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SupplyItem(Base):
    __tablename__ = "supply_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(String(120))
    price: Mapped[Optional[float]] = mapped_column(Float)
    cost_min: Mapped[Optional[float]] = mapped_column(Float)
    cost_max: Mapped[Optional[float]] = mapped_column(Float)
    delivery_time: Mapped[Optional[str]] = mapped_column(String(120))
    seller_rating: Mapped[Optional[float]] = mapped_column(Float)
    solution_type: Mapped[Optional[str]] = mapped_column(String(80))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    risk_notes: Mapped[Optional[str]] = mapped_column(Text)
    is_valid_supply: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    url: Mapped[Optional[str]] = mapped_column(String(500))
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
