
import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.catalog import University, Programme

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


def parse_decimal(value):
    if not value or not value.strip():
        return None
    try:
        return Decimal(value.strip())
    except InvalidOperation:
        raise ValueError(f"Invalid numeric value: {value}")


def parse_integer(value):
    if not value or not value.strip():
        return None
    try:
        return int(value.strip())
    except ValueError:
        raise ValueError(f"Invalid integer value: {value}")


def parse_date(value):
    if not value or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError(
            f"Invalid date: {value}. Use YYYY-MM-DD."
        )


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
    errors = []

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
                    errors.append(
                        f"Row {row_number}: Missing university, "
                        "country, programme name, or degree."
                    )
                    continue

                university = db.query(University).filter(
                    University.name.ilike(university_name),
                    University.country_code == country_code,
                    University.is_active.is_(True),
                ).first()

                if not university:
                    skipped += 1
                    errors.append(
                        f"Row {row_number}: University not found: "
                        f"{university_name} ({country_code})."
                    )
                    continue

                programme_data = {
                    "field_of_study": (
                        row.get("field_of_study") or ""
                    ).strip() or None,

                    "duration_months": parse_integer(
                        row.get("duration_months", "")
                    ),

                    "tuition_amount": parse_decimal(
                        row.get("tuition_amount", "")
                    ),

                    "tuition_currency": (
                        row.get("tuition_currency") or ""
                    ).strip().upper() or None,

                    "tuition_period": (
                        row.get("tuition_period") or ""
                    ).strip() or None,

                    "estimated_living_cost_amount": parse_decimal(
                        row.get("estimated_living_cost_amount", "")
                    ),

                    "living_cost_currency": (
                        row.get("living_cost_currency") or ""
                    ).strip().upper() or None,

                    "living_cost_period": (
                        row.get("living_cost_period") or ""
                    ).strip() or None,

                    "minimum_gpa": parse_decimal(
                        row.get("minimum_gpa", "")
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
                        row.get("application_deadline", "")
                    ),

                    "official_program_url": (
                        row.get("official_program_url") or ""
                    ).strip(),

                    "source_url": (
                        row.get("source_url") or ""
                    ).strip() or None,

                    "last_verified_at": parse_date(
                        row.get("last_verified_at", "")
                    ),

                    "is_active": True,
                }

                # Avoid storing an amount without its currency.
                if (
                    programme_data["tuition_amount"] is not None
                    and not programme_data["tuition_currency"]
                ):
                    raise ValueError(
                        "Tuition amount requires a currency."
                    )

                existing = db.query(Programme).filter(
                    Programme.university_id == university.id,
                    Programme.name.ilike(programme_name),
                    Programme.degree_level.ilike(degree_level),
                ).first()

                if existing:
                    for key, value in programme_data.items():
                        if value is not None and value != "":
                            setattr(existing, key, value)  
                    updated += 1
                else:
                    programme = Programme(
                        university_id=university.id,
                        name=programme_name,
                        degree_level=degree_level,
                        **programme_data,
                    )
                    db.add(programme)
                    imported += 1

            except (ValueError, TypeError) as error:
                skipped += 1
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
        "programmes_imported": imported,
        "programmes_updated": updated,
        "rows_skipped": skipped,
        "errors": errors[:50],
        "source": "Uploaded CSV",
    }
