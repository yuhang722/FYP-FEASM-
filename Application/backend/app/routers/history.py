from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..core.security import get_current_user
from ..models.stress import StressCauseRecord, StressResult
from ..models.user import User

router = APIRouter(tags=["History"])

@router.get("/history/{user_id}")
def get_user_history(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Cannot view another user's history")

    # Fetch results for the user, ordered by date
    results = db.query(StressResult)\
        .filter(StressResult.user_id == user_id)\
        .order_by(StressResult.created_at.asc())\
        .all()
    
    # Format for frontend
    history_data = []
    for r in results:
        cause_record = db.query(StressCauseRecord)\
            .filter(StressCauseRecord.stress_result_id == r.id)\
            .order_by(StressCauseRecord.updated_at.desc())\
            .first()
        history_data.append({
            "id": r.id,
            "score": r.score_percent,
            "score_percent": r.score_percent,
            "level": r.stress_level,
            "stress_level": r.stress_level,
            "stress_cause": cause_record.stress_cause if cause_record else None,
            "custom_cause": cause_record.custom_cause if cause_record else None,
            "created_at": r.created_at.isoformat(),
            # Format date as 'Mon' or 'Oct 27' for charts
            "formatted_date": r.created_at.strftime("%b %d"),
            "time": r.created_at.strftime("%I:%M %p")
        })
        
    return history_data
