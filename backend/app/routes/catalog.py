
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.database import get_db
from app.models.catalog import University, Programme
from app.schemas.catalog import (
    UniversityCreate,
    UniversityResponse,
    ProgrammeCreate,
    ProgrammeResponse,
)

router = APIRouter(prefix="/api/catalog", tags=["University Catalogue"])


# -------------------------
# UNIVERSITY ENDPOINTS
# -------------------------

@router.post(
    "/universities",
    response_model=UniversityResponse,
    status_code=201,
)
def create_university(
    university_data: UniversityCreate,
    db: Session = Depends(get_db),
):
    existing = db.query(University).filter(
        University.name == university_data.name,
        University.country_code == university_data.country_code,
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This university already exists in the catalogue.",
        )

    university = University(**university_data.model_dump())

    db.add(university)
    db.commit()
    db.refresh(university)

    return university


@router.get(
    "/universities",
    response_model=list[UniversityResponse],
)
def list_universities(
    country_code: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(University).filter(
        University.is_active.is_(True)
    )

    if country_code:
        query = query.filter(
            University.country_code == country_code.upper()
        )

    if search:
        query = query.filter(
            University.name.ilike(f"%{search}%")
        )

    return query.order_by(University.name).offset(skip).limit(limit).all()


@router.get(
    "/universities/{university_id}",
    response_model=UniversityResponse,
)
def get_university(
    university_id: int,
    db: Session = Depends(get_db),
):
    university = db.query(University).filter(
        University.id == university_id,
        University.is_active.is_(True),
    ).first()

    if not university:
        raise HTTPException(
            status_code=404,
            detail="University not found.",
        )

    return university


# -------------------------
# PROGRAMME ENDPOINTS
# -------------------------

@router.post(
    "/programmes",
    response_model=ProgrammeResponse,
    status_code=201,
)
def create_programme(
    programme_data: ProgrammeCreate,
    db: Session = Depends(get_db),
):
    university = db.query(University).filter(
        University.id == programme_data.university_id,
        University.is_active.is_(True),
    ).first()

    if not university:
        raise HTTPException(
            status_code=404,
            detail="University not found. Create the university first.",
        )

    programme = Programme(**programme_data.model_dump())

    db.add(programme)
    db.commit()
    db.refresh(programme)

    return programme



@router.get(
    "/programmes",
    response_model=list[ProgrammeResponse],
)
def list_programmes(
    country_code: Optional[str] = None,
    university_id: Optional[int] = None,
    degree_level: Optional[str] = None,
    field_of_study: Optional[str] = None,
    search: Optional[str] = None,
    tuition_currency: Optional[str] = None,
    max_tuition: Optional[float] = Query(None, ge=0),
    min_tuition: Optional[float] = Query(None, ge=0),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Programme)
        .join(University)
        .filter(
            Programme.is_active.is_(True),
            University.is_active.is_(True),
        )
    )

    # Filter by country
    if country_code:
        query = query.filter(
            University.country_code == country_code.upper()
        )

    # Filter by university
    if university_id is not None:
        query = query.filter(
            Programme.university_id == university_id
        )

    # Filter by degree type: MS, MSc, MA, MBA, etc.
    if degree_level:
        query = query.filter(
            Programme.degree_level.ilike(f"%{degree_level}%")
        )

    # Filter by academic field
    if field_of_study:
        query = query.filter(
            Programme.field_of_study.ilike(
                f"%{field_of_study}%"
            )
        )

    # Search programme name, field, or university name
    if search:
        search_term = f"%{search}%"

        query = query.filter(
            or_(
                Programme.name.ilike(search_term),
                Programme.field_of_study.ilike(search_term),
                University.name.ilike(search_term),
            )
        )

    # Filter by tuition currency
    if tuition_currency:
        query = query.filter(
            Programme.tuition_currency == tuition_currency.upper()
        )

    # Filter by minimum tuition
    if min_tuition is not None:
        query = query.filter(
            Programme.tuition_amount >= min_tuition
        )

    # Filter by maximum tuition
    if max_tuition is not None:
        query = query.filter(
            Programme.tuition_amount <= max_tuition
        )

    return (
        query.order_by(Programme.name)
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get(
    "/programmes/{programme_id}",
    response_model=ProgrammeResponse,
)
def get_programme(
    programme_id: int,
    db: Session = Depends(get_db),
):
    programme = db.query(Programme).filter(
        Programme.id == programme_id,
        Programme.is_active.is_(True),
    ).first()

    if not programme:
        raise HTTPException(
            status_code=404,
            detail="Programme not found.",
        )

    return programme
