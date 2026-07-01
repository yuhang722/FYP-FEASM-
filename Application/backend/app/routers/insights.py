from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_current_user
from ..models.stress import StressCauseRecord, StressReflection, StressResult
from ..models.user import User


router = APIRouter(tags=["Insights"])


def _normalized_level(level):
    if level == "Medium":
        return "Moderate"
    return level or "Unknown"


def _build_trend_message(results):
    if len(results) < 2:
        return "Complete more stress checks to see a clearer trend."

    now = datetime.utcnow()
    recent_start = now - timedelta(days=7)
    previous_start = now - timedelta(days=14)

    recent_scores = [
        result.score_percent for result in results
        if result.score_percent is not None and result.created_at >= recent_start
    ]
    previous_scores = [
        result.score_percent for result in results
        if result.score_percent is not None and previous_start <= result.created_at < recent_start
    ]

    if not recent_scores or not previous_scores:
        first_score = results[0].score_percent
        latest_score = results[-1].score_percent
        if first_score is None or latest_score is None:
            return "Complete more stress checks to see a clearer trend."
        if latest_score < first_score:
            return "Your latest stress score is lower than your earlier result."
        if latest_score > first_score:
            return "Your latest stress score is higher than your earlier result."
        return "Your stress score is steady based on available results."

    recent_avg = sum(recent_scores) / len(recent_scores)
    previous_avg = sum(previous_scores) / len(previous_scores)
    difference = recent_avg - previous_avg

    if difference <= -5:
        return "Your average stress score is lower than the previous week."
    if difference >= 5:
        return "Your average stress score is higher than the previous week."
    return "Your average stress score is steady compared with the previous week."


def _build_recommendation(latest_level, most_common_cause, journal_note_count):
    if latest_level == "High":
        return "Your latest result is high. Try a breathing exercise or Calm the Ocean before continuing."
    if most_common_cause:
        return f"Your most common stress cause is {most_common_cause}. Choose a coping tool that directly supports that situation."
    if journal_note_count == 0:
        return "Writing a feeling note can help you understand what is behind each stress result."
    return "Keep tracking your stress, causes, and reflections to build a clearer personal pattern."


@router.get("/insights")
def get_personal_insights(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = db.query(StressResult)\
        .filter(StressResult.user_id == current_user.id)\
        .order_by(StressResult.created_at.asc())\
        .all()

    causes = db.query(StressCauseRecord)\
        .filter(StressCauseRecord.user_id == current_user.id)\
        .all()

    journal_note_count = db.query(StressReflection)\
        .filter(StressReflection.user_id == current_user.id)\
        .count()

    scores = [result.score_percent for result in results if result.score_percent is not None]
    level_counts = Counter(_normalized_level(result.stress_level) for result in results)
    cause_values = [
        cause.custom_cause or cause.stress_cause
        for cause in causes
        if cause.custom_cause or cause.stress_cause
    ]
    cause_counts = Counter(cause_values)

    latest_result = results[-1] if results else None
    latest_level = _normalized_level(latest_result.stress_level) if latest_result else None
    average_score = round(sum(scores) / len(scores), 1) if scores else None
    most_common_cause = cause_counts.most_common(1)[0][0] if cause_counts else None

    return {
        "average_score": average_score,
        "latest_level": latest_level,
        "latest_score": latest_result.score_percent if latest_result else None,
        "most_common_cause": most_common_cause,
        "journal_note_count": journal_note_count,
        "total_assessments": len(results),
        "stress_distribution": {
            "Low": level_counts.get("Low", 0),
            "Moderate": level_counts.get("Moderate", 0) + level_counts.get("Medium", 0),
            "High": level_counts.get("High", 0),
        },
        "cause_distribution": dict(cause_counts.most_common(5)),
        "trend_message": _build_trend_message(results),
        "recommendation": _build_recommendation(latest_level, most_common_cause, journal_note_count),
    }
