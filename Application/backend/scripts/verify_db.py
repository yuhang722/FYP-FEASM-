import sys
import os
from sqlalchemy import inspect
from sqlalchemy.orm import Session

# Add the parent directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import engine, SessionLocal
from app.models.user import User

def verify_database():
    print("--- Database Verification ---\n")
    
    # 1. Inspect Tables
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"Existing Tables: {tables}")
    
    if not tables:
        print("❌ No tables found! Did you run init_db.py?")
        return

    # 2. Test User Creation
    db: Session = SessionLocal()
    try:
        # Check if test user exists
        test_email = "test@example.com"
        existing_user = db.query(User).filter(User.email == test_email).first()
        
        if not existing_user:
            print(f"\nCreating test user: {test_email}...")
            new_user = User(
                email=test_email,
                full_name="Test User",
                hashed_password="fakehash123", # In real app, hash this!
                role="user"
            )
            db.add(new_user)
            db.commit()
            print("✅ Test user created successfully!")
        else:
            print(f"\nℹ️ Test user {test_email} already exists.")
            
        # 3. Query User
        user = db.query(User).filter(User.email == test_email).first()
        print(f"\nVerified User from DB:")
        print(f"ID: {user.id}")
        print(f"Email: {user.email}")
        print(f"Role: {user.role}")
        print(f"Created At: {user.created_at}")
        
    except Exception as e:
        print(f"❌ Error during verification: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    verify_database()
