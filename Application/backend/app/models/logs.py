from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from datetime import datetime
from ..core.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    admin_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String)  # e.g., 'Created Tip', 'Deleted User'
    details = Column(Text)   # JSON string or description
    timestamp = Column(DateTime, default=datetime.utcnow)
