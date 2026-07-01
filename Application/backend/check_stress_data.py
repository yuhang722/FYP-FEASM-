from app.core.database import SessionLocal
from app.models.stress import StressResult

db = SessionLocal()
try:
    results = db.query(StressResult).all()
    print(f"\nTotal stress results in database: {len(results)}\n")
    
    if len(results) > 0:
        print("Recent 5 results:")
        for r in results[-5:]:
            print(f"  ID: {r.id} | User: {r.user_id} | Level: {r.stress_level} | Score: {r.score_percent}% | Date: {r.created_at}")
    else:
        print("No stress results found in database!")
        print("\nThis means the stress assessment is NOT saving to the database.")
        print("Check the /stress/analyze endpoint to ensure it's saving results.")
finally:
    db.close()
