
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_

from app.database import get_db
from app.models.catalog import FieldOfStudy, University, Programme
from app.schemas.catalog import (
    UniversityCreate,
    UniversityResponse,
    ProgrammeCreate,
    ProgrammeResponse,
    PaginatedDiscoveryResponse,
)
from app.services.catalog_validation import (
    detect_potential_duplicates,
    normalize_currency,
    normalize_programme_url,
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
    response: Response,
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

    total = query.count()
    response.headers["X-Total-Count"] = str(total)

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

    existing = db.query(Programme).filter(
        Programme.university_id == programme_data.university_id,
        Programme.name.ilike(programme_data.name.strip()),
        Programme.degree_level.ilike(programme_data.degree_level.strip()),
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This programme already exists for the selected university and degree level.",
        )

    normalised_new_url = normalize_programme_url(programme_data.official_program_url)
    if normalised_new_url:
        university_programmes = db.query(Programme).filter(
            Programme.university_id == programme_data.university_id,
            Programme.official_program_url.isnot(None),
        ).all()
        for existing_programme in university_programmes:
            if normalize_programme_url(existing_programme.official_program_url) == normalised_new_url:
                raise HTTPException(
                    status_code=409,
                    detail="A programme with this official programme URL already exists for the selected university.",
                )

    programme = Programme(**programme_data.model_dump())

    try:
        db.add(programme)
        db.commit()
        db.refresh(programme)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This programme already exists for the selected university and degree level.",
        )

    return programme



@router.get(
    "/duplicates",
)
def list_potential_duplicates(
    db: Session = Depends(get_db),
):
    """
    Read-only audit endpoint that reports potential duplicate programme records
    without deleting or modifying any data.
    """
    programmes = (
        db.query(Programme)
        .options(joinedload(Programme.university))
        .order_by(Programme.university_id, Programme.id)
        .all()
    )
    groups = detect_potential_duplicates(programmes)
    involved_ids = {
        record["id"]
        for group in groups
        for record in group["records"]
    }

    return {
        "total_groups": len(groups),
        "total_records_involved": len(involved_ids),
        "potential_duplicate_groups": groups,
        "notice": (
            "Read-only duplicate report. No database records were deleted or modified. "
            "Two similarly named programmes are only flagged when they belong to the same "
            "university and share an official URL or the same degree band, field, and name."
        ),
    }


@router.get(
    "/coverage",
)
def get_catalogue_coverage(
    db: Session = Depends(get_db),
):
    """
    Reports exact catalogue coverage distinguishing verified named programmes
    from institution-only records and historical College Scorecard field records.
    """
    total_universities = db.query(University).count()
    active_universities = db.query(University).filter(University.is_active.is_(True)).count()
    inactive_universities = total_universities - active_universities

    universities_with_programmes = (
        db.query(func.count(func.distinct(Programme.university_id)))
        .filter(Programme.is_active.is_(True))
        .scalar()
        or 0
    )

    total_programmes = db.query(Programme).count()
    active_programmes = db.query(Programme).filter(Programme.is_active.is_(True)).count()
    verified_programmes = (
        db.query(Programme)
        .filter(
            Programme.is_active.is_(True),
            Programme.last_verified_at.isnot(None),
        )
        .count()
    )
    with_tuition = (
        db.query(Programme)
        .filter(
            Programme.is_active.is_(True),
            Programme.tuition_amount.isnot(None),
            Programme.tuition_currency.isnot(None),
        )
        .count()
    )
    with_requirements = (
        db.query(Programme)
        .filter(
            Programme.is_active.is_(True),
            or_(
                Programme.minimum_gpa.isnot(None),
                Programme.academic_requirements.isnot(None),
                Programme.language_test.isnot(None),
                Programme.language_requirements.isnot(None),
            ),
        )
        .count()
    )
    with_deadline = (
        db.query(Programme)
        .filter(
            Programme.is_active.is_(True),
            Programme.application_deadline.isnot(None),
        )
        .count()
    )

    programmes_by_country = [
        {"country_code": row[0], "count": row[1]}
        for row in (
            db.query(University.country_code, func.count(Programme.id))
            .join(University, Programme.university_id == University.id)
            .filter(Programme.is_active.is_(True))
            .group_by(University.country_code)
            .order_by(func.count(Programme.id).desc())
            .all()
        )
    ]

    historical_fields_count = db.query(FieldOfStudy).count()

    return {
        "named_programmes": {
            "total": total_programmes,
            "active": active_programmes,
            "verified_with_date": verified_programmes,
            "with_tuition_and_currency": with_tuition,
            "with_any_requirements": with_requirements,
            "with_application_deadline": with_deadline,
            "by_country_code": programmes_by_country,
        },
        "institutions": {
            "total": total_universities,
            "active": active_universities,
            "inactive_historical": inactive_universities,
            "with_active_programmes": universities_with_programmes,
            "institution_only_active": max(0, active_universities - universities_with_programmes),
        },
        "historical_field_of_study_records": {
            "total": historical_fields_count,
            "note": (
                "College Scorecard field-of-study rows are historical completion records "
                "and are NOT named university programmes."
            ),
        },
    }


@router.get(
    "/programmes/search",
    response_model=PaginatedDiscoveryResponse,
)
def search_programmes(
    country: Optional[str] = None,
    country_code: Optional[str] = None,
    university: Optional[str] = None,
    university_id: Optional[int] = None,
    programme: Optional[str] = None,
    degree_level: Optional[str] = None,
    field_of_study: Optional[str] = None,
    tuition_currency: Optional[str] = None,
    min_tuition: Optional[float] = Query(None, ge=0),
    max_tuition: Optional[float] = Query(None, ge=0),
    has_verified_requirements: Optional[bool] = None,
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    base_query = (
        db.query(Programme)
        .join(University)
        .filter(
            Programme.is_active.is_(True),
            University.is_active.is_(True),
        )
    )

    total_programmes = base_query.count()
    total_universities = (
        base_query.with_entities(func.count(func.distinct(University.id))).scalar() or 0
    )

    countries = [
        row[0]
        for row in (
            base_query.with_entities(University.country)
            .distinct()
            .order_by(University.country)
            .all()
        )
        if row[0]
    ]

    degree_levels = [
        row[0]
        for row in (
            base_query.with_entities(Programme.degree_level)
            .distinct()
            .order_by(Programme.degree_level)
            .all()
        )
        if row[0]
    ]

    currencies = [
        row[0]
        for row in (
            base_query.with_entities(Programme.tuition_currency)
            .filter(Programme.tuition_currency.isnot(None))
            .distinct()
            .order_by(Programme.tuition_currency)
            .all()
        )
        if row[0]
    ]

    query = base_query.options(joinedload(Programme.university))

    if country:
        query = query.filter(University.country.ilike(country.strip()))

    if country_code:
        query = query.filter(University.country_code == country_code.strip().upper())

    if university:
        query = query.filter(University.name.ilike(f"%{university.strip()}%"))

    if university_id is not None:
        query = query.filter(Programme.university_id == university_id)

    if programme:
        query = query.filter(Programme.name.ilike(f"%{programme.strip()}%"))

    if degree_level:
        query = query.filter(Programme.degree_level.ilike(degree_level.strip()))

    if field_of_study:
        query = query.filter(Programme.field_of_study.ilike(f"%{field_of_study.strip()}%"))

    if tuition_currency:
        try:
            currency_code = normalize_currency(tuition_currency, "tuition_currency")
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error))
        query = query.filter(Programme.tuition_currency == currency_code)

    if min_tuition is not None and max_tuition is not None and min_tuition > max_tuition:
        raise HTTPException(
            status_code=422,
            detail="min_tuition cannot be greater than max_tuition.",
        )

    if min_tuition is not None:
        query = query.filter(Programme.tuition_amount >= min_tuition)

    if max_tuition is not None:
        query = query.filter(Programme.tuition_amount <= max_tuition)

    if has_verified_requirements is True:
        query = query.filter(
            Programme.last_verified_at.isnot(None),
            or_(
                Programme.minimum_gpa.isnot(None),
                Programme.academic_requirements.isnot(None),
                Programme.language_test.isnot(None),
                Programme.language_requirements.isnot(None),
            ),
        )
    elif has_verified_requirements is False:
        query = query.filter(
            or_(
                Programme.last_verified_at.is_(None),
                (
                    Programme.minimum_gpa.is_(None)
                    & Programme.academic_requirements.is_(None)
                    & Programme.language_test.is_(None)
                    & Programme.language_requirements.is_(None)
                ),
            )
        )

    if search:
        search_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Programme.name.ilike(search_term),
                Programme.field_of_study.ilike(search_term),
                University.name.ilike(search_term),
                University.country.ilike(search_term),
                University.city.ilike(search_term),
            )
        )

    total = query.count()
    items = (
        query.order_by(University.name, Programme.name)
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "items": items,
        "total": total,
        "skip": skip,
        "limit": limit,
        "total_programmes": total_programmes,
        "total_universities": total_universities,
        "filters": {
            "countries": countries,
            "degree_levels": degree_levels,
            "currencies": currencies,
        },
    }


@router.get(
    "/programmes",
    response_model=list[ProgrammeResponse],
)
def list_programmes(
    response: Response,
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

    total = query.count()
    response.headers["X-Total-Count"] = str(total)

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
