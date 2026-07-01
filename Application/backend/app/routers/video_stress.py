from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_current_user
from ..models.stress import StressResult
from ..models.user import User
from ..services.video_stress_analyzer import analyze_video_frames


router = APIRouter(tags=["Video Stress Analysis"])
LOW_CONFIDENCE_THRESHOLD = 0.5


@router.post("/analyze-video")
async def analyze_video_stress(
    frames: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not frames:
        raise HTTPException(status_code=400, detail="Please provide video frames for analysis")

    frame_contents = [await frame.read() for frame in frames]
    try:
        result = analyze_video_frames(frame_contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    explanation = (
        f"{result.stress_level} stress estimate based on "
        f"{result.valid_frame_count} valid frames from a short video scan."
    )

    if result.confidence < LOW_CONFIDENCE_THRESHOLD:
        return {
            "stress_result_id": None,
            "saved": False,
            "level": result.stress_level,
            "score": result.score_percent,
            "confidence": result.confidence,
            "probabilities": result.probabilities,
            "valid_frame_count": result.valid_frame_count,
            "total_frame_count": result.total_frame_count,
            "message": (
                "The model confidence is low for this scan. "
                "Please redo the analysis with your face clearly visible and steady lighting."
            ),
            "feature_count": len(result.features),
            "feature_names": result.feature_names,
        }

    stress_result = StressResult(
        user_id=current_user.id,
        stress_level=result.stress_level,
        score_percent=result.score_percent,
        confidence=result.confidence,
        valid_frame_count=result.valid_frame_count,
        total_frame_count=result.total_frame_count,
        explanation=explanation,
    )
    db.add(stress_result)
    db.commit()
    db.refresh(stress_result)

    return {
        "stress_result_id": stress_result.id,
        "saved": True,
        "level": result.stress_level,
        "score": result.score_percent,
        "confidence": result.confidence,
        "probabilities": result.probabilities,
        "valid_frame_count": result.valid_frame_count,
        "total_frame_count": result.total_frame_count,
        "message": explanation,
        "feature_count": len(result.features),
        "feature_names": result.feature_names,
    }
