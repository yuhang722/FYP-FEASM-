from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..core.database import get_db
from ..core.security import require_admin
from ..models.user import User
from ..models.stress import StressResult

router = APIRouter(tags=["Analytics"])

@router.get("/admin/analytics")
def get_analytics(db: Session = Depends(get_db), current_admin: User = Depends(require_admin)):
    # Total users (excluding admins)
    total_users = db.query(User).filter(User.role == "user").count()
    
    # Total assessments
    total_assessments = db.query(StressResult).count()
    
    # Average stress score from saved analysis records
    avg_score = db.query(func.avg(StressResult.score_percent)).scalar()
    avg_confidence = db.query(func.avg(StressResult.confidence)).filter(
        StressResult.confidence.isnot(None)
    ).scalar()
    
    # Stress level distribution
    stress_distribution = {
        "Low": db.query(StressResult).filter(StressResult.stress_level == "Low").count(),
        "Moderate": db.query(StressResult).filter(
            StressResult.stress_level.in_(["Moderate", "Medium"])
        ).count(),
        "High": db.query(StressResult).filter(StressResult.stress_level == "High").count(),
    }
    
    # Recent assessments (last 10)
    recent_assessments = db.query(StressResult, User)\
        .join(User, StressResult.user_id == User.id)\
        .order_by(StressResult.created_at.desc())\
        .limit(10)\
        .all()
    
    return {
        "total_users": total_users,
        "total_assessments": total_assessments,
        "avg_stress_score": float(avg_score) if avg_score else None,
        "avg_confidence": float(avg_confidence) if avg_confidence else None,
        "stress_distribution": stress_distribution,
        "recent_assessments": [{
            "user_name": user.full_name,
            "stress_level": result.stress_level,
            "score": result.score_percent,
            "created_at": result.created_at.isoformat()
        } for result, user in recent_assessments]
    }
