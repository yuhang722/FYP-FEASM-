from fastapi import APIRouter
from ..services.model_runtime import get_model_status


router = APIRouter(tags=["Model Runtime"])


@router.get("/model/status")
def model_status():
    return get_model_status()
