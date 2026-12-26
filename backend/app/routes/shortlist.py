from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.catalog import Programme
from app.models.profile import StudentProfile
from app.models.shortlist import ShortlistedProgramme
from app.schemas.shortlist import (
    ShortlistCreate,
    ShortlistItemResponse,
    ShortlistUpdate,
)
from app.services.financial_service import compute_financial_summary

router = APIRouter(
    prefix="/api/shortlist",
    tags=["Shortlist & Financial Planning"],
)


def _serialize_shortlist_item(item: ShortlistedProgramme) -> dict:
    programme = item.programme
    university = programme.university
    student = item.profile

    return {
        "id": item.id,
        "profile_id": item.profile_id,
        "programme_id": item.programme_id,
        "notes": item.notes,
        "custom_cost_label": item.custom_cost_label,
        "custom_cost_amount": (
            float(item.custom_cost_amount)
            if item.custom_cost_amount is not None
            else None
        ),
        "custom_cost_currency": item.custom_cost_currency,
        "custom_cost_period": item.custom_cost_period,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "programme": {
            "id": programme.id,
            "name": programme.name,
            "degree_level": programme.degree_level,
            "field_of_study": programme.field_of_study,
            "duration_months": programme.duration_months,
            "intake": programme.intake,
            "application_deadline": programme.application_deadline,
            "official_program_url": programme.official_program_url,
            "source_url": programme.source_url,
            "last_verified_at": programme.last_verified_at,
            "university_id": university.id,
            "university_name": university.name,
            "country": university.country,
            "city": university.city,
        },
        "financial_summary": compute_financial_summary(programme, student, item),
    }


def _get_loaded_item(shortlist_id: int, db: Session) -> ShortlistedProgramme | None:
    return (
        db.query(ShortlistedProgramme)
        .options(
            joinedload(ShortlistedProgramme.programme).joinedload(Programme.university),
            joinedload(ShortlistedProgramme.profile),
        )
        .filter(ShortlistedProgramme.id == shortlist_id)
        .first()
    )


@router.get("/{profile_id}", response_model=list[ShortlistItemResponse])
def list_shortlist(profile_id: int, db: Session = Depends(get_db)):
    student = db.query(StudentProfile).filter(StudentProfile.id == profile_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")

    items = (
        db.query(ShortlistedProgramme)
        .options(
            joinedload(ShortlistedProgramme.programme).joinedload(Programme.university),
            joinedload(ShortlistedProgramme.profile),
        )
        .filter(ShortlistedProgramme.profile_id == profile_id)
        .order_by(ShortlistedProgramme.created_at.desc())
        .all()
    )

    return [_serialize_shortlist_item(item) for item in items]


@router.post("/", response_model=ShortlistItemResponse, status_code=201)
def add_to_shortlist(payload: ShortlistCreate, db: Session = Depends(get_db)):
    student = db.query(StudentProfile).filter(StudentProfile.id == payload.profile_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")

    programme = db.query(Programme).filter(Programme.id == payload.programme_id).first()
    if not programme:
        raise HTTPException(status_code=404, detail="Programme not found.")

    existing = (
        db.query(ShortlistedProgramme)
        .filter(
            ShortlistedProgramme.profile_id == payload.profile_id,
            ShortlistedProgramme.programme_id == payload.programme_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="This programme is already in your shortlist.",
        )

    item = ShortlistedProgramme(
        profile_id=payload.profile_id,
        programme_id=payload.programme_id,
        notes=(payload.notes.strip() or None) if payload.notes else None,
        custom_cost_label=(payload.custom_cost_label.strip() or None) if payload.custom_cost_label else None,
        custom_cost_amount=payload.custom_cost_amount,
        custom_cost_currency=payload.custom_cost_currency,
        custom_cost_period=(payload.custom_cost_period.strip() or None) if payload.custom_cost_period else None,
    )

    try:
        db.add(item)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This programme is already in your shortlist.",
        )

    loaded = _get_loaded_item(item.id, db)
    return _serialize_shortlist_item(loaded)


@router.put("/{shortlist_id}", response_model=ShortlistItemResponse)
def update_shortlist_item(
    shortlist_id: int,
    payload: ShortlistUpdate,
    db: Session = Depends(get_db),
):
    item = _get_loaded_item(shortlist_id, db)
    if not item:
        raise HTTPException(status_code=404, detail="Shortlisted programme not found.")

    data = payload.model_dump(exclude_unset=True)
    if "notes" in data:
        item.notes = data["notes"].strip() if isinstance(data["notes"], str) and data["notes"].strip() else None
    if "custom_cost_label" in data:
        val = data["custom_cost_label"]
        item.custom_cost_label = val.strip() if isinstance(val, str) and val.strip() else None
    if "custom_cost_amount" in data:
        item.custom_cost_amount = data["custom_cost_amount"]
    if "custom_cost_currency" in data:
        item.custom_cost_currency = data["custom_cost_currency"]
    if "custom_cost_period" in data:
        val = data["custom_cost_period"]
        item.custom_cost_period = val.strip() if isinstance(val, str) and val.strip() else None

    if item.custom_cost_amount is not None and not item.custom_cost_currency:
        raise HTTPException(
            status_code=422,
            detail="Additional estimated cost amount requires a valid 3-letter currency code.",
        )

    db.commit()
    loaded = _get_loaded_item(item.id, db)
    return _serialize_shortlist_item(loaded)


@router.delete("/{shortlist_id}")
def remove_from_shortlist(shortlist_id: int, db: Session = Depends(get_db)):
    item = db.query(ShortlistedProgramme).filter(ShortlistedProgramme.id == shortlist_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Shortlisted programme not found.")

    db.delete(item)
    db.commit()
    return {"status": "removed", "id": shortlist_id}
