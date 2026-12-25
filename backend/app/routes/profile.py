
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.profile import StudentProfile
from app.schemas.profile import ProfileCreate, ProfileResponse

router = APIRouter(
    prefix="/api/profiles",
    tags=["Student Profiles"]
)


@router.post("/", response_model=ProfileResponse)
def create_profile(
    profile: ProfileCreate,
    db: Session = Depends(get_db)
):
    existing = db.query(StudentProfile).filter(
        StudentProfile.email == profile.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="A profile with this email already exists."
        )

    new_profile = StudentProfile(**profile.model_dump())

    db.add(new_profile)
    db.commit()
    db.refresh(new_profile)

    return new_profile


@router.get("/", response_model=list[ProfileResponse])
def get_profiles(db: Session = Depends(get_db)):
    return db.query(StudentProfile).all()


@router.get("/{profile_id}", response_model=ProfileResponse)
def get_profile(
    profile_id: int,
    db: Session = Depends(get_db)
):
    profile = db.query(StudentProfile).filter(
        StudentProfile.id == profile_id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=404,
            detail="Student profile not found."
        )

    return profile


@router.put("/{profile_id}", response_model=ProfileResponse)
def update_profile(
    profile_id: int,
    profile: ProfileCreate,
    db: Session = Depends(get_db)
):
    existing_profile = db.query(StudentProfile).filter(
        StudentProfile.id == profile_id
    ).first()

    if not existing_profile:
        raise HTTPException(
            status_code=404,
            detail="Student profile not found."
        )

    duplicate_email = db.query(StudentProfile).filter(
        StudentProfile.email == profile.email,
        StudentProfile.id != profile_id
    ).first()

    if duplicate_email:
        raise HTTPException(
            status_code=409,
            detail="Another profile already uses this email."
        )

    for key, value in profile.model_dump().items():
        setattr(existing_profile, key, value)

    db.commit()
    db.refresh(existing_profile)

    return existing_profile
