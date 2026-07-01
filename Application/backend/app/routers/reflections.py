from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, validator
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_current_user
from ..models.stress import StressReflection, StressResult
from ..models.user import User


router = APIRouter(tags=["Stress Reflections"])


class ReflectionCreate(BaseModel):
    stress_result_id: Optional[int] = None
    stress_level: Optional[str] = None
    feeling_note: str = Field(..., max_length=500)

    @validator("feeling_note")
    def feeling_note_must_not_be_empty(cls, value):
        if not value or not value.strip():
            raise ValueError("Please write your feeling before saving.")
        return value.strip()


class ReflectionUpdate(BaseModel):
    feeling_note: str = Field(..., max_length=500)

    @validator("feeling_note")
    def feeling_note_must_not_be_empty(cls, value):
        if not value or not value.strip():
            raise ValueError("Please write your feeling before saving.")
        return value.strip()


@router.post("/stress-reflections", status_code=status.HTTP_201_CREATED)
def create_stress_reflection(
    reflection: ReflectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stress_result = None
    if reflection.stress_result_id:
        stress_result = db.query(StressResult).filter(
            StressResult.id == reflection.stress_result_id,
            StressResult.user_id == current_user.id,
        ).first()
        if not stress_result:
            raise HTTPException(status_code=404, detail="Related stress result not found")
    else:
        stress_result = db.query(StressResult).filter(
            StressResult.user_id == current_user.id,
        ).order_by(StressResult.created_at.desc()).first()

    stress_level = reflection.stress_level
    if stress_result and not stress_level:
        stress_level = stress_result.stress_level

    saved_reflection = StressReflection(
        user_id=current_user.id,
        stress_result_id=stress_result.id if stress_result else None,
        stress_level=stress_level,
        feeling_note=reflection.feeling_note,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(saved_reflection)
    db.commit()
    db.refresh(saved_reflection)

    return {
        "id": saved_reflection.id,
        "user_id": saved_reflection.user_id,
        "stress_result_id": saved_reflection.stress_result_id,
        "stress_level": saved_reflection.stress_level,
        "feeling_note": saved_reflection.feeling_note,
        "created_at": saved_reflection.created_at.isoformat(),
        "updated_at": saved_reflection.updated_at.isoformat(),
        "message": "Your feeling note has been saved.",
    }


@router.get("/stress-reflections")
def get_stress_reflections(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reflections = db.query(StressReflection).filter(
        StressReflection.user_id == current_user.id,
    ).order_by(StressReflection.created_at.desc()).all()

    return [
        {
            "id": reflection.id,
            "user_id": reflection.user_id,
            "stress_result_id": reflection.stress_result_id,
            "stress_level": reflection.stress_level,
            "feeling_note": reflection.feeling_note,
            "created_at": reflection.created_at.isoformat(),
            "updated_at": reflection.updated_at.isoformat() if reflection.updated_at else None,
        }
        for reflection in reflections
    ]


@router.delete("/stress-reflections/{reflection_id}")
def delete_stress_reflection(
    reflection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reflection = db.query(StressReflection).filter(
        StressReflection.id == reflection_id,
        StressReflection.user_id == current_user.id,
    ).first()

    if not reflection:
        raise HTTPException(status_code=404, detail="Feeling note not found")

    db.delete(reflection)
    db.commit()

    return {"message": "Feeling note deleted successfully."}


@router.put("/stress-reflections/{reflection_id}")
def update_stress_reflection(
    reflection_id: int,
    reflection_update: ReflectionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reflection = db.query(StressReflection).filter(
        StressReflection.id == reflection_id,
        StressReflection.user_id == current_user.id,
    ).first()

    if not reflection:
        raise HTTPException(status_code=404, detail="Feeling note not found")

    reflection.feeling_note = reflection_update.feeling_note
    reflection.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(reflection)

    return {
        "id": reflection.id,
        "user_id": reflection.user_id,
        "stress_result_id": reflection.stress_result_id,
        "stress_level": reflection.stress_level,
        "feeling_note": reflection.feeling_note,
        "created_at": reflection.created_at.isoformat(),
        "updated_at": reflection.updated_at.isoformat() if reflection.updated_at else None,
        "message": "Your feeling note has been updated.",
    }
