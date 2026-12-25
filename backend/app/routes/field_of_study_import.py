
import csv
import io
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.catalog import University, FieldOfStudy


router = APIRouter(
    prefix="/api/integrations/college-scorecard",
    tags=["College Scorecard Field of Study"],
)

ZIP_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "scorecard"
    / "field_of_study.zip"
)


def parse_integer(value):
    if not value or value.strip().upper() in {"NA", "NULL", "N/A"}:
        return None

    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def parse_decimal(value):
    if not value or value.strip().upper() in {"NA", "NULL", "N/A"}:
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def import_master_records(db, csv_file, batch_size=1000):
    imported = 0
    updated = 0
    skipped = 0
    unmatched = 0
    batch = []

    # Load existing US institutions by College Scorecard UNITID.
    universities = {
        university.college_scorecard_id: university.id
        for university in db.query(University)
        .filter(
            University.country_code == "US",
            University.college_scorecard_id.isnot(None),
        )
        .all()
    }

    reader = csv.DictReader(
        io.TextIOWrapper(csv_file, encoding="utf-8-sig")
    )

    for row in reader:
        if row.get("CREDLEV", "").strip() != "5":
            continue

        unitid = parse_integer(row.get("UNITID"))

        if unitid is None:
            skipped += 1
            continue

        university_id = universities.get(unitid)

        if university_id is None:
            unmatched += 1

        record = {
            "university_id": university_id,
            "scorecard_institution_id": unitid,
            "opeid6": row.get("OPEID6"),
            "cip_code": row.get("CIPCODE", "").strip(),
            "cip_title": row.get("CIPDESC"),
            "credential_level": 5,
            "credential_description": row.get("CREDDESC"),
            "institution_control": row.get("CONTROL"),
            "is_main_campus": (
                True if row.get("MAIN") == "1"
                else False if row.get("MAIN") == "0"
                else None
            ),
            "completions_year_1": parse_integer(
                row.get("IPEDSCOUNT1")
            ),
            "completions_year_2": parse_integer(
                row.get("IPEDSCOUNT2")
            ),
            "median_earnings_1yr": parse_decimal(
                row.get("EARN_MDN_1YR")
            ),
            "median_debt_graduate": parse_decimal(
                row.get("DEBT_ALL_STGP_ANY_MDN")
            ),
            "raw_data": row,
        }

        batch.append(record)

        if len(batch) >= batch_size:
            inserted, changed = save_batch(db, batch)
            imported += inserted
            updated += changed
            batch = []

    if batch:
        inserted, changed = save_batch(db, batch)
        imported += inserted
        updated += changed

    return {
        "master_records_imported": imported,
        "master_records_updated": updated,
        "records_skipped": skipped,
        "records_without_university_match": unmatched,
    }


def save_batch(db, records):
    imported = 0
    updated = 0

    for record in records:
        existing = (
            db.query(FieldOfStudy)
            .filter(
                FieldOfStudy.scorecard_institution_id
                == record["scorecard_institution_id"],
                FieldOfStudy.cip_code == record["cip_code"],
                FieldOfStudy.credential_level == 5,
            )
            .first()
        )

        if existing:
            for key, value in record.items():
                setattr(existing, key, value)

            updated += 1

        else:
            db.add(FieldOfStudy(**record))
            imported += 1

    db.commit()

    return imported, updated


@router.post("/import-master-fields")
def import_master_fields(db: Session = Depends(get_db)):
    if not ZIP_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Dataset ZIP not found at {ZIP_PATH}",
        )

    try:
        with zipfile.ZipFile(ZIP_PATH) as archive:
            csv_names = [
                name for name in archive.namelist()
                if name.lower().endswith(".csv")
            ]

            if not csv_names:
                raise HTTPException(
                    status_code=400,
                    detail="No CSV file found inside the dataset ZIP.",
                )

            with archive.open(csv_names[0]) as csv_file:
                result = import_master_records(db, csv_file)

        return {
            "message": "Master's field-of-study import completed.",
            "source": "US Department of Education College Scorecard",
            **result,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Import failed: {str(error)}",
        )
