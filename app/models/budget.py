from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

from app.models.base import Base


class BudgetLine(Base):
    __tablename__ = "budget_lines"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False)
    category_id = Column(String, ForeignKey("categories.id"), nullable=False)
    business_unit_id = Column(String, nullable=False)
    amount = Column(Numeric(20, 4), nullable=False)
    budget_month = Column(DateTime, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=now(), nullable=False)
    updated_at = Column(DateTime, default=now(), onupdate=now(), nullable=False)

    category = relationship("Category", back_populates="budget_lines")
