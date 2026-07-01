from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, validator
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_current_user
from ..models.stress import StressCauseRecord, StressResult
from ..models.user import User


router = APIRouter(tags=["Stress Causes"])

CAUSE_OPTIONS = {
    "Study",
    "Assignment",
    "Exam",
    "Presentation",
    "Work",
    "Relationship",
    "Family",
    "Sleep Problem",
    "Health",
    "Financial Issue",
    "Social Pressure",
    "Unknown",
    "Other",
}


def requires_stress_cause(stress_level: Optional[str]) -> bool:
    normalized_level = str(stress_level or "").strip().lower()
    return normalized_level in {"medium", "moderate", "high"}


class StressCauseCreate(BaseModel):
    stress_result_id: int
    stress_level: Optional[str] = None
    stress_cause: str
    custom_cause: Optional[str] = None

    @validator("stress_cause")
    def stress_cause_must_be_valid(cls, value):
        if not value or not value.strip():
            raise ValueError("Please select a stress cause before saving.")
        cleaned_value = value.strip()
        if cleaned_value not in CAUSE_OPTIONS:
            raise ValueError("Please select a valid stress cause.")
        return cleaned_value

    @validator("custom_cause", always=True)
    def custom_cause_required_for_other(cls, value, values):
        cause = values.get("stress_cause")
        if cause == "Other" and (not value or not value.strip()):
            raise ValueError("Please write your custom stress cause.")
        return value.strip() if value else None


def format_stress_cause(record: StressCauseRecord, message: Optional[str] = None):
    payload = {
        "id": record.id,
        "user_id": record.user_id,
        "stress_result_id": record.stress_result_id,
        "stress_level": record.stress_level,
        "stress_cause": record.stress_cause,
        "custom_cause": record.custom_cause,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
    }
    if message:
        payload["message"] = message
    return payload


@router.post("/stress-causes", status_code=status.HTTP_201_CREATED)
def save_stress_cause(
    cause: StressCauseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stress_result = db.query(StressResult).filter(
        StressResult.id == cause.stress_result_id,
        StressResult.user_id == current_user.id,
    ).first()
    if not stress_result:
        raise HTTPException(status_code=404, detail="Related stress result not found")
    if not requires_stress_cause(stress_result.stress_level):
        raise HTTPException(
            status_code=400,
            detail="Stress cause is only needed for medium or high stress results.",
        )

    existing_record = db.query(StressCauseRecord).filter(
        StressCauseRecord.stress_result_id == stress_result.id,
        StressCauseRecord.user_id == current_user.id,
    ).first()

    if existing_record:
        existing_record.stress_level = cause.stress_level or stress_result.stress_level
        existing_record.stress_cause = cause.stress_cause
        existing_record.custom_cause = cause.custom_cause
        existing_record.updated_at = datetime.utcnow()
        saved_record = existing_record
    else:
        saved_record = StressCauseRecord(
            user_id=current_user.id,
            stress_result_id=stress_result.id,
            stress_level=cause.stress_level or stress_result.stress_level,
            stress_cause=cause.stress_cause,
            custom_cause=cause.custom_cause,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(saved_record)

    db.commit()
    db.refresh(saved_record)

    return format_stress_cause(saved_record, "Stress cause has been saved.")


@router.get("/stress-causes")
def get_stress_causes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    records = db.query(StressCauseRecord).filter(
        StressCauseRecord.user_id == current_user.id,
    ).order_by(StressCauseRecord.created_at.desc()).all()

    return [format_stress_cause(record) for record in records]


@router.put("/stress-causes/{cause_id}")
def update_stress_cause(
    cause_id: int,
    cause: StressCauseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(StressCauseRecord).filter(
        StressCauseRecord.id == cause_id,
        StressCauseRecord.user_id == current_user.id,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="Stress cause record not found")

    stress_result = db.query(StressResult).filter(
        StressResult.id == cause.stress_result_id,
        StressResult.user_id == current_user.id,
    ).first()
    if not stress_result:
        raise HTTPException(status_code=404, detail="Related stress result not found")
    if not requires_stress_cause(stress_result.stress_level):
        raise HTTPException(
            status_code=400,
            detail="Stress cause is only needed for medium or high stress results.",
        )

    record.stress_result_id = stress_result.id
    record.stress_level = cause.stress_level or stress_result.stress_level
    record.stress_cause = cause.stress_cause
    record.custom_cause = cause.custom_cause
    record.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(record)

    return format_stress_cause(record, "Stress cause has been updated.")


@router.delete("/stress-causes/{cause_id}")
def delete_stress_cause(
    cause_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(StressCauseRecord).filter(
        StressCauseRecord.id == cause_id,
        StressCauseRecord.user_id == current_user.id,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="Stress cause record not found")

    db.delete(record)
    db.commit()

    return {"message": "Stress cause has been deleted."}
