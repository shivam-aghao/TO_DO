import os
from pathlib import Path
from datetime import date, datetime, timedelta
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from backend.config import settings
from backend.routes import tasks, dashboard, analytics, calendar, settings as settings_route, study, auth, ai, leetcode, exams, productivity
from backend.database import db

app = FastAPI(
    title="AIRA API",
    description="Daily Productivity, Todo Tracker & Study Operating System",
    version="2.1.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(tasks.router)
app.include_router(dashboard.router)
app.include_router(analytics.router)
app.include_router(calendar.router)
app.include_router(settings_route.router)
app.include_router(study.router)
app.include_router(auth.router)
app.include_router(ai.router)
app.include_router(leetcode.router)
app.include_router(exams.router)
app.include_router(productivity.router)

# Root redirect & health
@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "AIRA", "version": "2.1.0"}

# Mount frontend directory for direct serving
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_index():
        return RedirectResponse(url="/static/index.html")

    @app.get("/leetcode")
    def serve_leetcode():
        return RedirectResponse(url="/static/leetcode.html")

    @app.get("/exams")
    def serve_exams():
        return RedirectResponse(url="/static/exams.html")

    @app.get("/habits")
    def serve_habits():
        return RedirectResponse(url="/static/habits.html")

    @app.get("/notes")
    def serve_notes():
        return RedirectResponse(url="/static/notes.html")

    @app.get("/goals")
    def serve_goals():
        return RedirectResponse(url="/static/goals.html")

    @app.get("/dashboard")
    def serve_dashboard():
        return RedirectResponse(url="/static/dashboard.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=settings.HOST, port=settings.PORT, reload=True)
