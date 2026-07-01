from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from ..core.database import Base

class StressResult(Base):
    __tablename__ = "stress_results"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    stress_level = Column(String)  # 'Low', 'Medium', 'High'
    score_percent = Column(Float)
    confidence = Column(Float, nullable=True)
    low_probability = Column(Float, nullable=True)
    medium_probability = Column(Float, nullable=True)
    high_probability = Column(Float, nullable=True)
    valid_frame_count = Column(Integer, nullable=True)
    total_frame_count = Column(Integer, nullable=True)
    feature_count = Column(Integer, nullable=True)
    model_name = Column(String, nullable=True)
    model_version = Column(String, nullable=True)
    explanation = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    user = relationship("User", backref="stress_results")

class StressReflection(Base):
    __tablename__ = "stress_reflections"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    stress_result_id = Column(Integer, ForeignKey("stress_results.id"), nullable=True, index=True)
    stress_level = Column(String, nullable=True)
    feeling_note = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="stress_reflections")
    stress_result = relationship("StressResult", backref="reflections")

class StressCauseRecord(Base):
    __tablename__ = "stress_cause_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    stress_result_id = Column(Integer, ForeignKey("stress_results.id"), index=True)
    stress_level = Column(String, nullable=True)
    stress_cause = Column(String)
    custom_cause = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="stress_cause_records")
    stress_result = relationship("StressResult", backref="cause_records")

class MiniGameSession(Base):
    __tablename__ = "mini_game_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    stress_result_id = Column(Integer, ForeignKey("stress_results.id"), nullable=True, index=True)
    activity_name = Column(String, default="Calm the Ocean")
    completion_status = Column(String, default="completed")
    final_progress = Column(Integer, default=100)
    related_stress_level = Column(String, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="mini_game_sessions")
    stress_result = relationship("StressResult", backref="mini_game_sessions")
