from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from ..core.database import get_db
from ..core.security import get_current_user, require_admin
from ..models.user import User

router = APIRouter(tags=["Users"])

class UserProfileUpdate(BaseModel):
    full_name: str
    email: str
    emergency_contact_number: Optional[str] = None
    emergency_contact_relationship: Optional[str] = None

@router.get("/users/{user_id}")
def get_user_profile(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Cannot view another user's profile")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "emergency_contact_number": user.emergency_contact_number,
        "emergency_contact_relationship": user.emergency_contact_relationship
    }

@router.put("/users/{user_id}")
def update_user_profile(
    user_id: int,
    profile: UserProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Cannot update another user's profile")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Update fields
    user.full_name = profile.full_name
    user.email = profile.email
    user.emergency_contact_number = profile.emergency_contact_number
    user.emergency_contact_relationship = profile.emergency_contact_relationship
    
    db.commit()
    db.refresh(user)
    
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "emergency_contact_number": user.emergency_contact_number,
        "emergency_contact_relationship": user.emergency_contact_relationship,
        "message": "Profile updated successfully"
    }

# Admin endpoint to list all users
@router.get("/admin/users")
def get_all_users(
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    query = db.query(User)
    
    # Filter out admin users, only show regular users
    query = query.filter(User.role == "user")
    
    # Apply search filter if provided
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (User.full_name.ilike(search_term)) | 
            (User.email.ilike(search_term))
        )
    
    users = query.all()
    
    return [{
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "created_at": user.created_at.isoformat() if user.created_at else None
    } for user in users]

# Admin endpoint to get user details with stress history
@router.get("/admin/users/{user_id}/details")
def get_user_details(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    from ..models.stress import StressResult
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get stress results
    stress_results = db.query(StressResult)\
        .filter(StressResult.user_id == user_id)\
        .order_by(StressResult.created_at.desc())\
        .limit(10)\
        .all()
    
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "emergency_contact_number": user.emergency_contact_number,
        "emergency_contact_relationship": user.emergency_contact_relationship,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "stress_results": [{
            "id": result.id,
            "stress_level": result.stress_level,
            "score": result.score_percent if result.score_percent else 0,
            "created_at": result.created_at.isoformat()
        } for result in stress_results]
    }
