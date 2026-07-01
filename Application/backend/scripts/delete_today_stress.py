import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.stress import StressResult
from app.models.user import User  # Provide context for User model if related
from datetime import datetime

def delete_todays_records():
    db = SessionLocal()
    try:
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        print(f"Deleting records created on or after: {today_start}")
        
        deleted_count = db.query(StressResult).filter(StressResult.created_at >= today_start).delete(synchronize_session=False)
        db.commit()
        print(f"✅ Deleted {deleted_count} records from today.")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    delete_todays_records()
