from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
import os
from .core.database import engine, Base
from .routers import auth
from .models import content, user, stress, logs # Ensure models are registered

# Create tables if they don't exist
Base.metadata.create_all(bind=engine)

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

app = FastAPI(title="Stress Management API")

@app.on_event("startup")
def startup_db_check():
    from .core.database import SessionLocal
    from .models.user import User
    db = SessionLocal()
    try:
        user_count = db.query(User).count()
        logger.info("Startup complete. Database connected with %s users.", user_count)
    except Exception as e:
        logger.exception("Database startup check failed: %s", e)
    finally:
        db.close()

# CORS Configuration
origins = [
    "http://localhost:5173", # Frontend URL
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
from .routers import history
app.include_router(history.router)
from .routers import content
app.include_router(content.router)
from .routers import users
app.include_router(users.router)
from .routers import analytics
app.include_router(analytics.router)
from .routers import model
app.include_router(model.router)
from .routers import reflections
app.include_router(reflections.router)
from .routers import stress_causes
app.include_router(stress_causes.router)
from .routers import insights
app.include_router(insights.router)
from .routers import video_stress
app.include_router(video_stress.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to Stress Management API"}
