import sys
import os
import random
from datetime import datetime, timedelta

# Add the parent directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.user import User
from app.models.stress import StressResult

def seed_realistic_history():
    db = SessionLocal()
    try:
        print("--- Seeding Realistic History ---\n")
        
        # Target User
        email = "yuhang@gmail.com"
        user = db.query(User).filter(User.email == email).first()
        
        if not user:
            print(f"❌ User {email} not found. Please run seed_db.py first.")
            return

        print(f"User found: {user.full_name}")

        # 1. Clear existing history for this user to avoid clutter
        deleted_count = db.query(StressResult).filter(StressResult.user_id == user.id).delete()
        print(f"Cleared {deleted_count} existing records.")
        db.commit()

        # 2. Generate 30 days of data
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=30)
        
        new_records = []
        current_date = start_date

        while current_date <= end_date:
            # Determine if it's a weekday (0=Mon, 6=Sun)
            is_weekend = current_date.weekday() >= 5
            
            # 1-3 entries per day
            num_entries = random.randint(1, 3)
            
            for _ in range(num_entries):
                # Random time between 8 AM and 10 PM
                hour = random.randint(8, 22)
                minute = random.randint(0, 59)
                record_time = current_date.replace(hour=hour, minute=minute, second=0)
                record_time = record_time.replace(second=0, microsecond=0)

                # Base score calculation
                if is_weekend:
                    # Weekends: Lower stress (10 - 50)
                    base_score = random.uniform(10, 50)
                else:
                    # Weekdays: Higher stress (30 - 90)
                    base_score = random.uniform(30, 90)
                
                # Add some time-of-day variance (Higher mid-day)
                if 11 <= hour <= 15:
                    base_score += random.uniform(5, 15)
                
                # Cap at 100
                final_score = min(base_score, 100)
                final_score = max(final_score, 0) # Cap at 0 just in case

                # Determine Level and Message
                if final_score < 40:
                    level = "Low"
                    messages = ["Feeling relaxed.", "Good state of mind.", "Calm and focused."]
                elif final_score < 70:
                    level = "Moderate"
                    messages = ["A bit stressed.", "Busy day.", "Feeling the pressure."]
                else:
                    level = "High"
                    messages = ["High anxiety detected.", "Overwhelmed.", "Need a break!"]
                
                explanation = random.choice(messages)

                # Create Record
                record = StressResult(
                    user_id=user.id,
                    stress_level=level,
                    score_percent=round(final_score, 1),
                    explanation=explanation,
                    created_at=record_time
                )
                new_records.append(record)
            
            current_date += timedelta(days=1)

        # Sort by time just to be neat (though DB insertion order doesn't strictly matter for querying if we order by date)
        new_records.sort(key=lambda x: x.created_at)

        db.add_all(new_records)
        db.commit()
        
        print(f"✅ Successfully added {len(new_records)} realistic stress records spanning last 30 days.")

    except Exception as e:
        print(f"❌ Error seeding history: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_realistic_history()
