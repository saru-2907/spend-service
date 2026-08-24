from sqlalchemy import Column, DateTime, String

from app.models.base import Base


class SavedReport(Base):
    __tablename__ = "saved_reports"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    report_type = Column(String, nullable=False)
    scope = Column(String, nullable=True)  # JSON payload
    owner_id = Column(String, nullable=False)
    description = Column(String, nullable=True)
    last_generated_at = Column(DateTime, nullable=True)
    last_export_format = Column(String, nullable=True)
    last_export_at = Column(DateTime, nullable=True)
    last_exported_by = Column(String, nullable=True)
