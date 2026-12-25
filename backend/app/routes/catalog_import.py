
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
    tags=["Catalogue Import"],
)


def optional_date(value):
    value = (value or "").strip()
    return date.fromisoformat(value) if value else None


def optional_decimal(value):
    value = (value or "").strip()
    return Decimal(value) if value else None


def optional_int(value):
    value = (value or "").strip()
    return int(value) if value else None


@router.post("/import-csv")
async def import_catalogue_csv(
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
            detail="File must use UTF-8 encoding.",
        )

    required_columns = {
        "university_name",
        "country",
        "country_code",
        "programme_name",
        "degree_level",
        "programme_source_url",
    }

    if not reader.fieldnames or not required_columns.issubset(
        set(reader.fieldnames)
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "message": "CSV is missing required columns.",
                "required_columns": sorted(required_columns),
            },
        )

    imported = 0
    skipped = 0
    errors = []

    for row_number, row in enumerate(reader, start=2):
        try:
            university_name = (row.get("university_name") or "").strip()
            country = (row.get("country") or "").strip()
            country_code = (row.get("country_code") or "").strip().upper()
            programme_name = (row.get("programme_name") or "").strip()
            degree_level = (row.get("degree_level") or "").strip()

            if not all([
                university_name,
                country,
                country_code,
                programme_name,
                degree_level,
            ]):
                raise ValueError("Missing required information.")

            if len(country_code) != 2:
                raise ValueError("Country code must contain two letters.")

            university = db.query(University).filter(
                University.name == university_name,
                University.country_code == country_code,
            ).first()

            if not university:
                university = University(
                    name=university_name,
                    country=country,
                    country_code=country_code,
                    city=(row.get("city") or "").strip() or None,
                    website_url=(row.get("website_url") or "").strip() or None,
                    official_source_url=(
                        row.get("university_source_url") or ""
                    ).strip() or None,
                    last_verified_at=optional_date(
                        row.get("university_last_verified_at")
                    ),
                    is_active=True,
                )
                db.add(university)
                db.flush()

            duplicate = db.query(Programme).filter(
                Programme.university_id == university.id,
                Programme.name == programme_name,
                Programme.degree_level == degree_level,
            ).first()

            if duplicate:
                skipped += 1
                continue

            programme = Programme(
                university_id=university.id,
                name=programme_name,
                degree_level=degree_level,
                field_of_study=(
                    row.get("field_of_study") or ""
                ).strip() or None,
                duration_months=optional_int(row.get("duration_months")),
                tuition_amount=optional_decimal(row.get("tuition_amount")),
                tuition_currency=(
                    row.get("tuition_currency") or ""
                ).strip().upper() or None,
                tuition_period=(
                    row.get("tuition_period") or ""
                ).strip() or None,
                estimated_living_cost_amount=optional_decimal(
                    row.get("living_cost_amount")
                ),
                living_cost_currency=(
                    row.get("living_cost_currency") or ""
                ).strip().upper() or None,
                living_cost_period=(
                    row.get("living_cost_period") or ""
                ).strip() or None,
                minimum_gpa=optional_decimal(row.get("minimum_gpa")),
                academic_requirements=(
                    row.get("academic_requirements") or ""
                ).strip() or None,
                language_test=(
                    row.get("language_test") or ""
                ).strip() or None,
                language_minimum_score=(
                    row.get("language_minimum_score") or ""
                ).strip() or None,
                intake=(row.get("intake") or "").strip() or None,
                application_deadline=optional_date(
                    row.get("application_deadline")
                ),
                official_program_url=(
                    row.get("programme_url") or ""
                ).strip() or None,
                source_url=(
                    row.get("programme_source_url") or ""
                ).strip() or None,
                last_verified_at=optional_date(
                    row.get("programme_last_verified_at")
                ),
                is_active=True,
            )

            db.add(programme)
            db.flush()
            imported += 1

        except (ValueError, InvalidOperation, TypeError) as error:
            db.rollback()
            errors.append({
                "row": row_number,
                "error": str(error),
            })
            continue

        except Exception as error:
            db.rollback()
            errors.append({
                "row": row_number,
                "error": "Database or import error: " + str(error),
            })
            continue

    if imported:
        db.commit()

    return {
        "message": "CSV import completed.",
        "programmes_imported": imported,
        "duplicates_skipped": skipped,
        "errors_count": len(errors),
        "errors": errors,
    }
