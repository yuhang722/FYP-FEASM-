from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, validator
from typing import Optional
from ..core.database import get_db
from ..core.security import get_current_user, require_admin
from ..models.content import Tip, SupportResource, Sound, BreathingPattern
from ..models.stress import StressResult
from ..models.user import User
from ..models.logs import AuditLog

router = APIRouter(tags=["Content"])

# --- Schemas ---
class TipBase(BaseModel):
    title: str
    content: str
    level: str

class TipCreate(TipBase):
    pass

class TipUpdate(TipBase):
    pass

class ResourceBase(BaseModel):
    name: str
    type: str
    contact_info: str
    description: str

class ResourceCreate(ResourceBase):
    pass

class ResourceUpdate(ResourceBase):
    pass


def format_tip(tip: Tip):
    return {
        "id": tip.id,
        "title": tip.title,
        "content": tip.content,
        "level": tip.level,
        "created_at": tip.created_at.isoformat() if tip.created_at else None,
    }


def format_resource(resource: SupportResource):
    return {
        "id": resource.id,
        "name": resource.name,
        "type": resource.type,
        "contact_info": resource.contact_info,
        "description": resource.description,
    }


def format_sound(sound: Sound):
    return {
        "id": sound.id,
        "name": sound.name,
        "url": sound.url,
        "icon_color": sound.icon_color,
    }


def format_breathing(pattern: BreathingPattern):
    return {
        "id": pattern.id,
        "name": pattern.name,
        "inhale": pattern.inhale,
        "hold1": pattern.hold1,
        "exhale": pattern.exhale,
        "hold2": pattern.hold2,
        "description": pattern.description,
    }


# --- User Endpoints ---

@router.get("/tips/recommended/{user_id}")
def get_recommended_tips(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Cannot view tips for another user")

    # 1. Get latest stress result
    latest_result = db.query(StressResult)\
        .filter(StressResult.user_id == user_id)\
        .order_by(StressResult.created_at.desc())\
        .first()
    
    current_level = "Moderate" # Default fall back
    if latest_result:
        current_level = latest_result.stress_level
        
    # 2. Get tips matching level
    tips = db.query(Tip).filter(Tip.level == current_level).all()
    
    # If no tips found for that level, return generic ones or all
    if not tips:
        tips = db.query(Tip).limit(3).all()
        
    return {
        "current_stress_level": current_level,
        "tips": [format_tip(tip) for tip in tips]
    }

@router.get("/resources/{user_id}")
def get_resources(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Cannot view resources for another user")

    # 1. Public resources
    public_resources = db.query(SupportResource).all()
    
    # 2. Personal SOS contact
    user = db.query(User).filter(User.id == user_id).first()
    personal_contact = None
    if user and user.emergency_contact_number:
        personal_contact = {
            "name": f"SOS: {user.emergency_contact_relationship}",
            "type": "Personal",
            "contact_info": user.emergency_contact_number,
            "description": f"Your designated {user.emergency_contact_relationship}."
        }
        
    return {
        "public": [format_resource(resource) for resource in public_resources],
        "personal": personal_contact
    }

# --- Admin Endpoints (CRUD) ---

@router.get("/admin/tips")
def get_all_tips(db: Session = Depends(get_db), current_admin: User = Depends(require_admin)):
    return [format_tip(tip) for tip in db.query(Tip).all()]

@router.post("/admin/tips")
def create_tip(
    tip: TipCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    # Create Tip
    new_tip = Tip(title=tip.title, content=tip.content, level=tip.level)
    db.add(new_tip)
    db.commit()
    db.refresh(new_tip)
    
    # Audit Log
    log = AuditLog(admin_id=current_admin.id, action="Created Tip", details=f"Created tip: {new_tip.title} ({new_tip.level})")
    db.add(log)
    db.commit()
    
    return format_tip(new_tip)

@router.put("/admin/tips/{tip_id}")
def update_tip(
    tip_id: int,
    tip: TipUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_tip = db.query(Tip).filter(Tip.id == tip_id).first()
    if not db_tip:
        raise HTTPException(status_code=404, detail="Tip not found")
    
    db_tip.title = tip.title
    db_tip.content = tip.content
    db_tip.level = tip.level
    db.commit()
    db.refresh(db_tip)
    
    # Audit Log
    log = AuditLog(admin_id=current_admin.id, action="Updated Tip", details=f"Updated tip ID {tip_id}: {db_tip.title}")
    db.add(log)
    db.commit()
    
    return format_tip(db_tip)

@router.delete("/admin/tips/{tip_id}")
def delete_tip(
    tip_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_tip = db.query(Tip).filter(Tip.id == tip_id).first()
    if not db_tip:
        raise HTTPException(status_code=404, detail="Tip not found")
    
    title = db_tip.title
    db.delete(db_tip)
    db.commit()
    
    # Audit Log
    log = AuditLog(admin_id=current_admin.id, action="Deleted Tip", details=f"Deleted tip ID {tip_id}: {title}")
    db.add(log)
    db.commit()
    
    return {"message": "Tip deleted successfully"}

# --- Resources CRUD ---

@router.get("/admin/resources")
def get_all_resources(db: Session = Depends(get_db), current_admin: User = Depends(require_admin)):
    return [format_resource(resource) for resource in db.query(SupportResource).all()]

@router.post("/admin/resources")
def create_resource(
    res: ResourceCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    new_res = SupportResource(
        name=res.name,
        type=res.type,
        contact_info=res.contact_info,
        description=res.description
    )
    db.add(new_res)
    db.commit()
    db.refresh(new_res)
    
    # Audit Log
    log = AuditLog(admin_id=current_admin.id, action="Created Resource", details=f"Created resource: {new_res.name}")
    db.add(log)
    db.commit()
    
    return format_resource(new_res)

@router.put("/admin/resources/{resource_id}")
def update_resource(
    resource_id: int,
    res: ResourceUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_res = db.query(SupportResource).filter(SupportResource.id == resource_id).first()
    if not db_res:
        raise HTTPException(status_code=404, detail="Resource not found")
    
    db_res.name = res.name
    db_res.type = res.type
    db_res.contact_info = res.contact_info
    db_res.description = res.description
    db.commit()
    db.refresh(db_res)
    
    # Audit Log
    log = AuditLog(admin_id=current_admin.id, action="Updated Resource", details=f"Updated resource ID {resource_id}: {db_res.name}")
    db.add(log)
    db.commit()
    
    return format_resource(db_res)

@router.delete("/admin/resources/{resource_id}")
def delete_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_res = db.query(SupportResource).filter(SupportResource.id == resource_id).first()
    if not db_res:
        raise HTTPException(status_code=404, detail="Resource not found")
    
    name = db_res.name
    db.delete(db_res)
    db.commit()
    
    # Audit Log
    log = AuditLog(admin_id=current_admin.id, action="Deleted Resource", details=f"Deleted resource ID {resource_id}: {name}")
    db.add(log)
    db.commit()
    
    return {"message": "Resource deleted successfully"}

# --- Sounds CRUD ---

class SoundBase(BaseModel):
    name: str
    url: str

class SoundCreate(SoundBase):
    pass

class SoundUpdate(SoundBase):
    pass

@router.get("/sounds")
def get_all_sounds(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return [format_sound(sound) for sound in db.query(Sound).all()]

@router.post("/admin/sounds")
def create_sound(
    sound: SoundCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    new_sound = Sound(name=sound.name, url=sound.url)
    db.add(new_sound)
    db.commit()
    db.refresh(new_sound)
    
    # Audit
    log = AuditLog(admin_id=current_admin.id, action="Created Sound", details=f"Created sound: {new_sound.name}")
    db.add(log)
    db.commit()
    
    return format_sound(new_sound)

@router.put("/admin/sounds/{sound_id}")
def update_sound(
    sound_id: int,
    sound: SoundUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_sound = db.query(Sound).filter(Sound.id == sound_id).first()
    if not db_sound:
        raise HTTPException(status_code=404, detail="Sound not found")
    
    db_sound.name = sound.name
    db_sound.url = sound.url
    db.commit()
    db.refresh(db_sound)
    
    # Audit
    log = AuditLog(admin_id=current_admin.id, action="Updated Sound", details=f"Updated sound ID {sound_id}: {db_sound.name}")
    db.add(log)
    db.commit()
    
    return format_sound(db_sound)

@router.delete("/admin/sounds/{sound_id}")
def delete_sound(
    sound_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_sound = db.query(Sound).filter(Sound.id == sound_id).first()
    if not db_sound:
        raise HTTPException(status_code=404, detail="Sound not found")
    
    name = db_sound.name
    db.delete(db_sound)
    db.commit()
    
    # Audit
    log = AuditLog(admin_id=current_admin.id, action="Deleted Sound", details=f"Deleted sound: {name}")
    db.add(log)
    db.commit()
    
    return {"message": "Sound deleted"}

# --- Breathing Patterns CRUD ---

class BreathingBase(BaseModel):
    name: str
    inhale: int
    hold1: int
    exhale: int
    hold2: int = 0
    description: str

    @validator("description")
    def description_must_not_be_empty(cls, value):
        if not value or not value.strip():
            raise ValueError("Please add a short user brief for this breathing exercise.")
        return value.strip()

class BreathingCreate(BreathingBase):
    pass

class BreathingUpdate(BreathingBase):
    pass

@router.get("/breathing")
def get_all_breathing(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return [format_breathing(pattern) for pattern in db.query(BreathingPattern).all()]

@router.post("/admin/breathing")
def create_breathing(
    pat: BreathingCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    new_pat = BreathingPattern(
        name=pat.name,
        inhale=pat.inhale,
        hold1=pat.hold1,
        exhale=pat.exhale,
        hold2=pat.hold2,
        description=pat.description
    )
    db.add(new_pat)
    db.commit()
    db.refresh(new_pat)
    
    # Audit
    log = AuditLog(admin_id=current_admin.id, action="Created Breathing Pattern", details=f"Created pattern: {new_pat.name}")
    db.add(log)
    db.commit()
    
    return format_breathing(new_pat)

@router.put("/admin/breathing/{pat_id}")
def update_breathing(
    pat_id: int,
    pat: BreathingUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_pat = db.query(BreathingPattern).filter(BreathingPattern.id == pat_id).first()
    if not db_pat:
        raise HTTPException(status_code=404, detail="Pattern not found")
    
    db_pat.name = pat.name
    db_pat.inhale = pat.inhale
    db_pat.hold1 = pat.hold1
    db_pat.exhale = pat.exhale
    db_pat.hold2 = pat.hold2
    db_pat.description = pat.description
    db.commit()
    db.refresh(db_pat)
    
    # Audit
    log = AuditLog(admin_id=current_admin.id, action="Updated Breathing Pattern", details=f"Updated pattern ID {pat_id}: {db_pat.name}")
    db.add(log)
    db.commit()
    
    return format_breathing(db_pat)

@router.delete("/admin/breathing/{pat_id}")
def delete_breathing(
    pat_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin)
):
    db_pat = db.query(BreathingPattern).filter(BreathingPattern.id == pat_id).first()
    if not db_pat:
        raise HTTPException(status_code=404, detail="Pattern not found")
    
    name = db_pat.name
    db.delete(db_pat)
    db.commit()
    
    # Audit
    log = AuditLog(admin_id=current_admin.id, action="Deleted Breathing Pattern", details=f"Deleted pattern: {name}")
    db.add(log)
    db.commit()
    
    return {"message": "Pattern deleted"}
