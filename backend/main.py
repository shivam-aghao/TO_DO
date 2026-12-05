import os
from pathlib import Path
from datetime import date, datetime, timedelta
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from backend.config import settings
from backend.routes import tasks, dashboard, analytics, calendar, settings as settings_route, study, auth, ai, leetcode, exams, productivity, course, practicals, courses, daily, os_hub, semester
from backend.database import db
from backend.database.auth_context import resolve_user_from_bearer, set_current_user_id, reset_current_user_id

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


@app.middleware("http")
async def auth_user_context_middleware(request: Request, call_next):
    auth_header = request.headers.get("Authorization")
    ctx_token = None
    if auth_header:
        user_info = resolve_user_from_bearer(auth_header)
        if not user_info and request.url.path.startswith("/api/") and not request.url.path.startswith("/api/auth/"):
            return JSONResponse(status_code=401, content={"detail": "Session expired or invalid token. Please sign in again."})
        if user_info:
            ctx_token = set_current_user_id(user_info["id"])
    try:
        response = await call_next(request)
        return response
    finally:
        if ctx_token is not None:
            reset_current_user_id(ctx_token)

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
app.include_router(course.router)
app.include_router(practicals.router)
app.include_router(courses.router)
app.include_router(daily.router)
app.include_router(os_hub.router)
app.include_router(semester.router)

# Root redirect & health
@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "AIRA", "version": "2.1.0"}

# Mount frontend directory for direct serving
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    if (FRONTEND_DIR / "icons").exists():
        app.mount("/icons", StaticFiles(directory=str(FRONTEND_DIR / "icons")), name="icons")

    if (FRONTEND_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")

    @app.get("/favicon.ico")
    def serve_favicon():
        fav = FRONTEND_DIR / "icons" / "favicon.ico"
        if fav.exists():
            return FileResponse(str(fav), media_type="image/x-icon")
        return FileResponse(str(FRONTEND_DIR / "icons" / "icon-192.png"), media_type="image/png")

    @app.get("/manifest.json")
    def serve_manifest():
        return FileResponse(str(FRONTEND_DIR / "manifest.json"), media_type="application/manifest+json")

    @app.get("/service-worker.js")
    def serve_sw():
        return FileResponse(str(FRONTEND_DIR / "service-worker.js"), media_type="application/javascript")

    @app.get("/offline.html")
    def serve_offline():
        return FileResponse(str(FRONTEND_DIR / "offline.html"), media_type="text/html")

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

    @app.get("/my-day")
    def serve_my_day():
        return RedirectResponse(url="/static/my-day.html")

    @app.get("/weekly-review")
    def serve_weekly_review():
        return RedirectResponse(url="/static/weekly-review.html")

    @app.get("/courses")
    def serve_courses():
        return RedirectResponse(url="/static/courses.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=settings.HOST, port=settings.PORT, reload=True)
