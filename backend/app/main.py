
from app.routes.programme_import import router as programme_import_router
from app.routes.academic_discovery import router as academic_discovery_router
from app.routes.field_of_study_import import router as field_of_study_import_router
from app.routes.college_scorecard import router as college_scorecard_router
from app.routes.catalog_import import router as catalog_import_router
from app.routes.catalog import router as catalog_router
from app.routes.recommendations import router as recommendation_router
from app.routes.ai import router as ai_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.database import engine, Base
from app.models.catalog import University, Programme, FieldOfStudy
from app.models.profile import StudentProfile
from app.models.shortlist import ShortlistedProgramme
from app.routes.profile import router as profile_router
from app.routes.shortlist import router as shortlist_router

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI Study Abroad Copilot",
    description="AI-powered study abroad planning platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)


app.include_router(profile_router)
app.include_router(ai_router)
app.include_router(recommendation_router)
app.include_router(catalog_router)
app.include_router(catalog_import_router)
app.include_router(college_scorecard_router)
app.include_router(field_of_study_import_router)
app.include_router(academic_discovery_router)
app.include_router(programme_import_router)
app.include_router(shortlist_router)

@app.get("/")
def home():
    return {
        "message": "AI Study Abroad Copilot API is running!",
        "status": "success"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "AI Study Abroad Copilot"
    }
