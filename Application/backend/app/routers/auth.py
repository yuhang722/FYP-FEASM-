from fastapi import APIRouter, Depends, HTTPException, status
import logging
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from ..core.database import get_db
from ..models.user import User
from ..core.security import create_access_token, verify_password

router = APIRouter(tags=["Authentication"])
logger = logging.getLogger(__name__)

class LoginRequest(BaseModel):
    email: str
    password: str

class LoginResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    access_token: Optional[str] = None
    token_type: Optional[str] = None

@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == request.email).first()
    
    if not user:
        logger.warning("Login failed for unknown email: %s", request.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    if not verify_password(request.password, user.hashed_password):
        logger.warning("Login failed for email: %s", request.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    logger.info("Login successful for user_id=%s role=%s", user.id, user.role)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "access_token": create_access_token({"sub": str(user.id), "role": user.role}),
        "token_type": "bearer"
    }

class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    emergency_contact_number: str = None
    emergency_contact_relationship: str = None

@router.post("/register", response_model=LoginResponse)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    # Check if user exists
    existing_user = db.query(User).filter(User.email == request.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )
    
    # Create new user
    from ..core.security import get_password_hash
    new_user = User(
        email=request.email,
        full_name=request.full_name,
        hashed_password=get_password_hash(request.password),
        role="user",
        emergency_contact_number=request.emergency_contact_number,
        emergency_contact_relationship=request.emergency_contact_relationship
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    logger.info("Registered new user_id=%s", new_user.id)
    
    return {
        "id": new_user.id,
        "email": new_user.email,
        "full_name": new_user.full_name,
        "role": new_user.role
    }
