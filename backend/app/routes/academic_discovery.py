
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.catalog import FieldOfStudy, University
from app.services.academic_taxonomy import get_cip_discipline


router = APIRouter(
    prefix="/api/academic-discovery",
    tags=["Academic Field Discovery"],
)


@router.get("/disciplines")
def list_disciplines(
    db: Session = Depends(get_db),
):
    """
    List broad academic disciplines represented in historical
    Master's field-of-study records.
    """

    rows = (
        db.query(
            FieldOfStudy.cip_code,
            FieldOfStudy.cip_title,
            func.count(FieldOfStudy.id).label("record_count"),
        )
        .filter(FieldOfStudy.credential_level == 5)
        .group_by(
            FieldOfStudy.cip_code,
            FieldOfStudy.cip_title,
        )
        .all()
    )

    disciplines = {}

    for row in rows:
        category = get_cip_discipline(row.cip_code)

        if category not in disciplines:
            disciplines[category] = {
                "discipline": category,
                "distinct_cip_fields": 0,
                "historical_records": 0,
            }

        disciplines[category]["distinct_cip_fields"] += 1
        disciplines[category]["historical_records"] += row.record_count

    return {
        "total_disciplines": len(disciplines),
        "total_cip_fields": len(rows),
        "disciplines": sorted(
            disciplines.values(),
            key=lambda item: item["discipline"],
        ),
        "data_type": "Historical Master's field-of-study records",
    }


@router.get("/fields")
def search_academic_fields(
    search: Optional[str] = Query(default=None, min_length=2),
    discipline: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """
    Search historical Master's fields by title, CIP code,
    or broad discipline.
    """

    query = db.query(
        FieldOfStudy.cip_code,
        FieldOfStudy.cip_title,
        func.count(FieldOfStudy.id).label("record_count"),
        func.count(
            func.distinct(FieldOfStudy.university_id)
        ).label("linked_institution_count"),
    ).filter(
        FieldOfStudy.credential_level == 5
    )

    if search:
        query = query.filter(
            or_(
                FieldOfStudy.cip_title.ilike(f"%{search}%"),
                FieldOfStudy.cip_code.ilike(f"%{search}%"),
            )
        )

    rows = (
        query.group_by(
            FieldOfStudy.cip_code,
            FieldOfStudy.cip_title,
        )
        .order_by(FieldOfStudy.cip_title)
        .all()
    )

    results = []

    for row in rows:
        category = get_cip_discipline(row.cip_code)

        if discipline and category.lower() != discipline.lower():
            continue

        results.append({
            "cip_code": row.cip_code,
            "field": row.cip_title,
            "discipline": category,
            "historical_records": row.record_count,
            "linked_institutions": row.linked_institution_count,
        })

        if len(results) >= limit:
            break

    return {
        "total_results": len(results),
        "fields": results,
        "data_type": "Historical Master's field-of-study records",
        "notice": (
            "Historical completions do not confirm that a university "
            "currently offers this programme."
        ),
    }


@router.get("/fields/{cip_code}/institutions")
def get_field_institutions(
    cip_code: str,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """
    Return institutions associated with historical records
    for a specific CIP code.
    """

    rows = (
        db.query(
            University.id,
            University.name,
            University.country,
            University.state,
            University.city,
            University.is_active,
            func.count(FieldOfStudy.id).label("historical_completions_records"),
        )
        .join(
            FieldOfStudy,
            FieldOfStudy.university_id == University.id,
        )
        .filter(
            FieldOfStudy.cip_code == cip_code,
            FieldOfStudy.credential_level == 5,
        )
        .group_by(
            University.id,
            University.name,
            University.country,
            University.state,
            University.city,
            University.is_active,
        )
        .order_by(
            func.count(FieldOfStudy.id).desc(),
            University.name,
        )
        .limit(limit)
        .all()
    )

    return {
        "cip_code": cip_code,
        "total_institutions": len(rows),
        "institutions": [
            {
                "university_id": row.id,
                "name": row.name,
                "country": row.country,
                "state": row.state,
                "city": row.city,
                "is_active": row.is_active,
                "historical_records": row.historical_completions_records,
            }
            for row in rows
        ],
        "data_type": "Historical Master's field-of-study records",
    }
