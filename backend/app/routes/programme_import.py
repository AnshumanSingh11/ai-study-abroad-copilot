
import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.catalog import University, Programme
from app.services.catalog_validation import (
    normalize_currency,
    normalize_programme_url,
    validate_amount_currency_pair,
    validate_http_url,
    validate_iso_date,
    validate_non_negative_decimal,
    validate_positive_int,
)

router = APIRouter(
    prefix="/api/catalog",
    tags=["Programme CSV Import"],
)

REQUIRED_COLUMNS = {
    "university_name",
    "country_code",
    "programme_name",
    "degree_level",
    "field_of_study",
    "official_program_url",
}


def parse_decimal(value, field_name="amount"):
    return validate_non_negative_decimal(value, field_name)


def parse_integer(value, field_name="integer"):
    return validate_positive_int(value, field_name)


def parse_date(value, field_name="date"):
    return validate_iso_date(value, field_name)


def validate_url(value, field_name: str, required: bool = False):
    return validate_http_url(value, field_name=field_name, required=required)


@router.post("/import-programmes-csv")
async def import_programmes_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a CSV file.",
        )

    content = await file.read()

    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="CSV must use UTF-8 encoding.",
        )

    if not reader.fieldnames:
        raise HTTPException(
            status_code=400,
            detail="CSV file is empty or has no header row.",
        )

    reader.fieldnames = [
        name.strip().lower() if name else ""
        for name in reader.fieldnames
    ]

    missing = REQUIRED_COLUMNS - set(reader.fieldnames)

    if missing:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "CSV is missing required columns.",
                "missing_columns": sorted(missing),
            },
        )

    imported = 0
    updated = 0
    skipped = 0
    failed = 0
    errors = []
    potential_duplicates = []

    try:
        for row_number, row in enumerate(reader, start=2):
            try:
                university_name = (
                    row.get("university_name") or ""
                ).strip()

                country_code = (
                    row.get("country_code") or ""
                ).strip().upper()

                programme_name = (
                    row.get("programme_name") or ""
                ).strip()

                degree_level = (
                    row.get("degree_level") or ""
                ).strip()

                if not all([
                    university_name,
                    country_code,
                    programme_name,
                    degree_level,
                ]):
                    skipped += 1
                    failed += 1
                    errors.append(
                        f"Row {row_number}: Missing university, "
                        "country, programme name, or degree."
                    )
                    continue

                if len(country_code) != 2:
                    raise ValueError("Country code must contain two letters.")

                university = db.query(University).filter(
                    University.name.ilike(university_name),
                    University.country_code == country_code,
                    University.is_active.is_(True),
                ).first()

                if not university:
                    skipped += 1
                    failed += 1
                    errors.append(
                        f"Row {row_number}: University not found: "
                        f"{university_name} ({country_code})."
                    )
                    continue

                official_program_url = validate_url(
                    row.get("official_program_url"),
                    "official_program_url",
                    required=True,
                )
                source_url = validate_url(
                    row.get("source_url"),
                    "source_url",
                    required=False,
                )

                tuition_amount = parse_decimal(
                    row.get("tuition_amount", ""),
                    "tuition_amount",
                )
                tuition_currency = normalize_currency(
                    row.get("tuition_currency"),
                    "tuition_currency",
                )
                validate_amount_currency_pair(tuition_amount, tuition_currency, "Tuition")

                living_cost_amount = parse_decimal(
                    row.get("estimated_living_cost_amount", ""),
                    "estimated_living_cost_amount",
                )
                living_cost_currency = normalize_currency(
                    row.get("living_cost_currency"),
                    "living_cost_currency",
                )
                validate_amount_currency_pair(
                    living_cost_amount,
                    living_cost_currency,
                    "Estimated living cost",
                )

                programme_data = {
                    "field_of_study": (
                        row.get("field_of_study") or ""
                    ).strip() or None,

                    "duration_months": parse_integer(
                        row.get("duration_months", ""),
                        "duration_months",
                    ),

                    "tuition_amount": tuition_amount,

                    "tuition_currency": tuition_currency,

                    "tuition_period": (
                        row.get("tuition_period") or ""
                    ).strip() or None,

                    "estimated_living_cost_amount": living_cost_amount,

                    "living_cost_currency": living_cost_currency,

                    "living_cost_period": (
                        row.get("living_cost_period") or ""
                    ).strip() or None,

                    "minimum_gpa": parse_decimal(
                        row.get("minimum_gpa", ""),
                        "minimum_gpa",
                    ),

                    "academic_requirements": (
                        row.get("academic_requirements") or ""
                    ).strip() or None,

                    "language_test": (
                        row.get("language_test") or ""
                    ).strip() or None,

                    "language_minimum_score": (
                        row.get("language_minimum_score") or ""
                    ).strip() or None,

                    "language_requirements": (
                        row.get("language_requirements") or ""
                    ).strip() or None,

                    "intake": (
                        row.get("intake") or ""
                    ).strip() or None,

                    "application_deadline": parse_date(
                        row.get("application_deadline", ""),
                        "application_deadline",
                    ),

                    "official_program_url": official_program_url,

                    "source_url": source_url,

                    "last_verified_at": parse_date(
                        row.get("last_verified_at", ""),
                        "last_verified_at",
                    ),

                    "is_active": True,
                }

                with db.begin_nested():
                    existing = db.query(Programme).filter(
                        Programme.university_id == university.id,
                        Programme.name.ilike(programme_name),
                        Programme.degree_level.ilike(degree_level),
                    ).first()
                    match_reason = "matching_university_name_degree"

                    if not existing and official_program_url:
                        normalised_url = normalize_programme_url(official_program_url)
                        university_programmes = db.query(Programme).filter(
                            Programme.university_id == university.id,
                            Programme.official_program_url.isnot(None),
                        ).all()
                        for candidate in university_programmes:
                            if normalize_programme_url(candidate.official_program_url) == normalised_url:
                                existing = candidate
                                match_reason = "exact_official_url_match"
                                break

                    if existing:
                        for key, value in programme_data.items():
                            if value is not None and value != "":
                                setattr(existing, key, value)
                        updated += 1
                        potential_duplicates.append({
                            "row": row_number,
                            "programme_name": programme_name,
                            "existing_programme_id": existing.id,
                            "existing_programme_name": existing.name,
                            "action": "updated_existing_preserving_populated_fields",
                            "reason": match_reason,
                        })
                    else:
                        programme = Programme(
                            university_id=university.id,
                            name=programme_name,
                            degree_level=degree_level,
                            **programme_data,
                        )
                        db.add(programme)
                        db.flush()
                        imported += 1

            except (ValueError, TypeError) as error:
                skipped += 1
                failed += 1
                errors.append(
                    f"Row {row_number}: {str(error)}"
                )

        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Import failed. Database changes were rolled back.",
        )

    return {
        "message": "Programme CSV import completed.",
        "inserted_count": imported,
        "updated_count": updated,
        "skipped_count": 0,
        "failed_count": failed,
        "programmes_imported": imported,
        "programmes_updated": updated,
        "rows_skipped": skipped,
        "errors": errors[:50],
        "potential_duplicates": potential_duplicates,
        "source_provenance": {
            "filename": file.filename,
            "importer": "/api/catalog/import-programmes-csv",
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "data_target": "Named university programmes (separate from College Scorecard data)",
        },
        "source": "Uploaded CSV",
    }
