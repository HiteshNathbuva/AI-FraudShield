"""SQLite schema for AI FraudShield.

`transaction_analyses` stores every analysed transaction together with the exact model
inputs and the prediction. Tables from the earlier multi-role prototype are no longer
declared here, and nothing in the application drops them, so existing records stay in place.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from core.utils import utcnow


class Base(DeclarativeBase):
    pass


class TransactionAnalysis(Base):
    __tablename__ = "transaction_analyses"
    __table_args__ = (
        Index("ix_analysis_created", "created_at"),
        Index("ix_analysis_transaction_at", "transaction_at"),
        Index("ix_analysis_verdict", "verdict"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)  # "form" or "csv"
    source_file: Mapped[str | None] = mapped_column(String(160), nullable=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    transaction_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Raw inputs as the user entered them.
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    customer_avg_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    transaction_hour_ist: Mapped[int] = mapped_column(Integer, nullable=False)
    usual_hour_start: Mapped[int] = mapped_column(Integer, nullable=False)
    usual_hour_end: Mapped[int] = mapped_column(Integer, nullable=False)
    merchant_category: Mapped[str] = mapped_column(String(40), nullable=False)
    transaction_city: Mapped[str] = mapped_column(String(80), nullable=False)
    home_city: Mapped[str] = mapped_column(String(80), nullable=False)
    channel: Mapped[str] = mapped_column(String(40), nullable=False)
    usual_channel: Mapped[str] = mapped_column(String(40), nullable=False)
    recent_count: Mapped[int] = mapped_column(Integer, nullable=False)

    # Derived model inputs, stored so every prediction can be reproduced.
    features_json: Mapped[str] = mapped_column(Text, nullable=False)

    # Model output.
    probability: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    risk_category: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    indicators: Mapped[str] = mapped_column(Text, nullable=False)
    model_algorithm: Mapped[str] = mapped_column(String(40), nullable=False)
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(String(120), nullable=False)
