# MindBalance

MindBalance is a facial-expression stress analysis and stress management system.

The application includes:
- React frontend for user stress analysis, history, self-care tools, mini game, feeling journal, insights, and admin pages.
- FastAPI backend with authentication, stress history, content management, analytics, stress causes, reflections, and video stress analysis APIs.
- Facial feature extraction using Swin-FER emotion features and OpenGraphAU action-unit features.
- UBFC-Phys-based stress classifier training utilities.

## Project Structure

```text
Application/
  backend/   FastAPI backend, database setup scripts, ML training/inference code
  frontend/  Vite React frontend
```

## Files Not Included In Git

The following local/generated files are intentionally ignored:
- `.env` secrets
- SQLite database files
- `node_modules/` and `dist/`
- large pretrained model checkpoints (`.pt`, `.pth`)
- generated classifier outputs (`.pkl`, evaluation outputs)
- local dataset CSV/files

Set up these files locally using the backend README and environment examples.