import os
import sys
from datetime import datetime, timedelta
import random

# Add the parent directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.models.content import SupportResource, Tip
from app.models.stress import StressResult
from app.models.user import User


def create_user_if_missing(db, email, full_name, password, role, **extra_fields):
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        print(f"{role.title()} {email} already exists.")
        return existing_user

    print(f"Creating {role}: {email}")
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=get_password_hash(password),
        role=role,
        **extra_fields,
    )
    db.add(user)
    db.flush()
    return user


def seed_database():
    db = SessionLocal()
    try:
        print("--- Seeding Database ---\n")

        demo_user_email = os.getenv("SEED_USER_EMAIL")
        demo_user_password = os.getenv("SEED_USER_PASSWORD")
        admin_email = os.getenv("SEED_ADMIN_EMAIL")
        admin_password = os.getenv("SEED_ADMIN_PASSWORD")

        demo_user = None
        if demo_user_email and demo_user_password:
            demo_user = create_user_if_missing(
                db,
                email=demo_user_email,
                full_name=os.getenv("SEED_USER_NAME", "Demo User"),
                password=demo_user_password,
                role="user",
                emergency_contact_number=os.getenv("SEED_USER_EMERGENCY_CONTACT"),
                emergency_contact_relationship=os.getenv("SEED_USER_EMERGENCY_RELATIONSHIP"),
            )
        else:
            print("Skipping demo user. Set SEED_USER_EMAIL and SEED_USER_PASSWORD to create one.")

        if admin_email and admin_password:
            create_user_if_missing(
                db,
                email=admin_email,
                full_name=os.getenv("SEED_ADMIN_NAME", "Admin User"),
                password=admin_password,
                role="admin",
            )
        else:
            print("Skipping admin user. Set SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD to create one.")

        if db.query(Tip).count() == 0:
            print("Seeding Tips...")
            tips = [
                Tip(title="Maintain Momentum", content="You're doing great! Keep your routine.", level="Low"),
                Tip(title="Practice Gratitude", content="Write down 3 things you are grateful for today.", level="Low"),
                Tip(title="Take a Walk", content="A 10-minute walk boosts endorphins.", level="Moderate"),
                Tip(title="Box Breathing", content="Inhale 4s, hold 4s, exhale 4s, hold 4s.", level="Moderate"),
                Tip(title="Grounding Technique", content="Name 5 things you see, 4 you feel, and 3 you hear.", level="High"),
                Tip(title="Reach Out", content="Contact someone you trust or a support service.", level="High"),
            ]
            db.add_all(tips)

        if db.query(SupportResource).count() == 0:
            print("Seeding Resources...")
            resources = [
                SupportResource(
                    name="University Counselor",
                    type="Counseling",
                    contact_info="Add your campus counseling contact",
                    description="University counseling services.",
                ),
                SupportResource(
                    name="Emotional Support Hotline",
                    type="Hotline",
                    contact_info="Add local support hotline contact",
                    description="Emotional support service.",
                ),
            ]
            db.add_all(resources)

        if demo_user and db.query(StressResult).filter(StressResult.user_id == demo_user.id).count() == 0:
            print(f"Seeding sample stress history for {demo_user.email}...")
            results = []
            for index in range(5):
                results.append(StressResult(
                    user_id=demo_user.id,
                    stress_level=random.choice(["Low", "Moderate", "High"]),
                    score_percent=random.uniform(20, 90),
                    explanation="Automated seed data.",
                    created_at=datetime.utcnow() - timedelta(days=5 - index),
                ))
            db.add_all(results)

        db.commit()
        print("\nDatabase seeded successfully!")

    except Exception as exc:
        db.rollback()
        print(f"Error seeding database: {exc}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()