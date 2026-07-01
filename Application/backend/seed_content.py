from app.core.database import SessionLocal, engine
from app.models.content import Sound, BreathingPattern, Base

# Ensure tables exist (redundant if app started, but good for safety)
Base.metadata.create_all(bind=engine)

db = SessionLocal()

try:
    # Seed Sounds
    if db.query(Sound).count() == 0:
        print("Seeding Sounds...")
        sounds = [
            Sound(name="Rainy Mood", url="https://cdn.pixabay.com/download/audio/2022/07/04/audio_306231920d.mp3"),
            Sound(name="Forest Walk", url="https://cdn.pixabay.com/download/audio/2022/05/27/audio_1808fbf07a.mp3"),
            Sound(name="Soft Piano", url="https://cdn.pixabay.com/download/audio/2022/03/15/audio_c8c8a73467.mp3")
        ]
        db.add_all(sounds)
        db.commit()
        print("Sounds added.")
    else:
        print("Sounds already exist.")

    # Seed Breathing Patterns
    if db.query(BreathingPattern).count() == 0:
        print("Seeding Breathing Patterns...")
        patterns = [
            BreathingPattern(name="4-7-8 Relax", inhale=4, hold1=7, exhale=8, hold2=0, description="Classic relaxation technique."),
            BreathingPattern(name="Box Focus", inhale=4, hold1=4, exhale=4, hold2=4, description="Navy SEAL technique for focus.")
        ]
        db.add_all(patterns)
        db.commit()
        print("Breathing Patterns added.")
    else:
        print("Breathing Patterns already exist.")

except Exception as e:
    print(f"Error seeding: {e}")
finally:
    db.close()
