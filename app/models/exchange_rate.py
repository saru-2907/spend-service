from sqlalchemy import Column, String, Numeric, DateTime
from sqlalchemy.sql.functions import now

from app.models.base import Base


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"

    id = Column(String, primary_key=True)
    from_currency = Column(String, nullable=False)
    to_currency = Column(String, nullable=False)
    rate_date = Column(DateTime, nullable=False)
    rate_value = Column(Numeric(12, 6), nullable=False)
    provider = Column(String, default="OpenExchangeRates", nullable=False)
    created_at = Column(DateTime, default=now(), nullable=False)
