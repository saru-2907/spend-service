from datetime import datetime
from decimal import Decimal
from app.schemas.base import BaseSchema

class ExchangeRateBase(BaseSchema):
    from_currency: str
    to_currency: str
    rate_date: datetime
    rate_value: Decimal
    provider: str = "OpenExchangeRates"

class ExchangeRateCreate(ExchangeRateBase):
    id: str

class ExchangeRateResponse(ExchangeRateBase):
    id: str
    created_at: datetime
