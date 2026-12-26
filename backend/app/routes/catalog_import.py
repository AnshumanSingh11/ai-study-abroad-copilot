
import csv
import io
from datetime import datetime, timezone
from decimal import InvalidOperation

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
    tags=["Catalogue Import"],
)


def optional_date(value, field_name="date"):
    return validate_iso_date(value, field_name)


def optional_decimal(value, field_name="amount"):
    return validate_non_negative_decimal(value, field_name)


def optional_int(value, field_name="integer"):
    return validate_positive_int(value, field_name)


def validate_url(value, field_name: str, required: bool = False):
    return validate_http_url(value, field_name=field_name, required=required)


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
    potential_duplicates = []

    for row_number, row in enumerate(reader, start=2):
        try:
            with db.begin_nested():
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

                programme_source_url = validate_url(
                    row.get("programme_source_url"),
                    "programme_source_url",
                    required=True,
                )
                programme_url = validate_url(
                    row.get("programme_url"),
                    "programme_url",
                    required=False,
                )
                website_url = validate_url(
                    row.get("website_url"),
                    "website_url",
                    required=False,
                )
                university_source_url = validate_url(
                    row.get("university_source_url"),
                    "university_source_url",
                    required=False,
                )

                tuition_amount = optional_decimal(row.get("tuition_amount"), "tuition_amount")
                tuition_currency = normalize_currency(
                    row.get("tuition_currency"),
                    "tuition_currency",
                )
                validate_amount_currency_pair(tuition_amount, tuition_currency, "Tuition")

                living_cost_amount = optional_decimal(
                    row.get("living_cost_amount"),
                    "living_cost_amount",
                )
                living_cost_currency = normalize_currency(
                    row.get("living_cost_currency"),
                    "living_cost_currency",
                )
                validate_amount_currency_pair(
                    living_cost_amount,
                    living_cost_currency,
                    "Living cost",
                )

                university = db.query(University).filter(
                    University.name.ilike(university_name),
                    University.country_code == country_code,
                ).first()

                if not university:
                    university = University(
                        name=university_name,
                        country=country,
                        country_code=country_code,
                        city=(row.get("city") or "").strip() or None,
                        website_url=website_url,
                        official_source_url=university_source_url,
                        last_verified_at=optional_date(
                            row.get("university_last_verified_at"),
                            "university_last_verified_at",
                        ),
                        is_active=True,
                    )
                    db.add(university)
                    db.flush()

                duplicate = db.query(Programme).filter(
                    Programme.university_id == university.id,
                    Programme.name.ilike(programme_name),
                    Programme.degree_level.ilike(degree_level),
                ).first()
                duplicate_reason = "matching_university_name_degree"

                if not duplicate and programme_url:
                    normalised_url = normalize_programme_url(programme_url)
                    existing_programmes = db.query(Programme).filter(
                        Programme.university_id == university.id,
                        Programme.official_program_url.isnot(None),
                    ).all()
                    for existing_programme in existing_programmes:
                        if normalize_programme_url(existing_programme.official_program_url) == normalised_url:
                            duplicate = existing_programme
                            duplicate_reason = "exact_official_url_match"
                            break

                if duplicate:
                    skipped += 1
                    potential_duplicates.append({
                        "row": row_number,
                        "programme_name": programme_name,
                        "existing_programme_id": duplicate.id,
                        "existing_programme_name": duplicate.name,
                        "reason": duplicate_reason,
                    })
                    continue

                programme = Programme(
                    university_id=university.id,
                    name=programme_name,
                    degree_level=degree_level,
                    field_of_study=(
                        row.get("field_of_study") or ""
                    ).strip() or None,
                    duration_months=optional_int(
                        row.get("duration_months"),
                        "duration_months",
                    ),
                    tuition_amount=tuition_amount,
                    tuition_currency=tuition_currency,
                    tuition_period=(
                        row.get("tuition_period") or ""
                    ).strip() or None,
                    estimated_living_cost_amount=living_cost_amount,
                    living_cost_currency=living_cost_currency,
                    living_cost_period=(
                        row.get("living_cost_period") or ""
                    ).strip() or None,
                    minimum_gpa=optional_decimal(
                        row.get("minimum_gpa"),
                        "minimum_gpa",
                    ),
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
                        row.get("application_deadline"),
                        "application_deadline",
                    ),
                    official_program_url=programme_url,
                    source_url=programme_source_url,
                    last_verified_at=optional_date(
                        row.get("programme_last_verified_at"),
                        "programme_last_verified_at",
                    ),
                    is_active=True,
                )

                db.add(programme)
                db.flush()
            imported += 1

        except (ValueError, InvalidOperation, TypeError) as error:
            errors.append({
                "row": row_number,
                "error": str(error),
            })
            continue

        except Exception as error:
            errors.append({
                "row": row_number,
                "error": "Database or import error: " + str(error),
            })
            continue

    if imported:
        db.commit()

    return {
        "message": "CSV import completed.",
        "inserted_count": imported,
        "updated_count": 0,
        "skipped_count": skipped,
        "failed_count": len(errors),
        "programmes_imported": imported,
        "duplicates_skipped": skipped,
        "errors_count": len(errors),
        "errors": errors,
        "potential_duplicates": potential_duplicates,
        "source_provenance": {
            "filename": file.filename,
            "importer": "/api/catalog/import-csv",
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "data_target": "Named university and programme catalogue (separate from College Scorecard data)",
        },
    }
