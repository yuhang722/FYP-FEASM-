from sqlalchemy import Column, Integer, String, Text, DateTime
from datetime import datetime
from ..core.database import Base

class Tip(Base):
    __tablename__ = "tips"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String)
    content = Column(Text)
    level = Column(String)  # 'Low', 'High', etc.
    created_at = Column(DateTime, default=datetime.utcnow)

class SupportResource(Base):
    __tablename__ = "support_resources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    type = Column(String)  # 'Hotline', 'Website'
    contact_info = Column(String)
    description = Column(Text)

class Sound(Base):
    __tablename__ = "sounds"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    url = Column(String)
    icon_color = Column(String, default="bg-violet-500") # For UI consistency

class BreathingPattern(Base):
    __tablename__ = "breathing_patterns"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String) # e.g. "4-7-8 Relax"
    inhale = Column(Integer)
    hold1 = Column(Integer)
    exhale = Column(Integer)
    hold2 = Column(Integer, default=0)
    description = Column(Text)
