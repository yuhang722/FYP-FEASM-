# Backend Setup

## Environment

Create a `.env` file in `Application/backend` using `.env.example` as the template.

Important values:

```text
SECRET_KEY=replace-this-with-a-long-random-secret
DATABASE_URL=sqlite:///./stress_app.db
UBFC_STRESS_CLASSIFIER_PATH=outputs/best_ubfc_stress_classifier
MIN_VALID_VIDEO_FRAMES=5
```

`SECRET_KEY` should stay fixed. If it changes, existing login tokens become invalid after backend restart.

## Database

Run this after pulling changes or changing models:

```bash
python scripts/setup_database.py
```

The setup script creates missing tables and safely adds supported new SQLite columns without deleting existing data.

## Run Backend

```bash
uvicorn app.main:app --reload
```

FastAPI docs are available at:

```text
http://127.0.0.1:8000/docs
```
