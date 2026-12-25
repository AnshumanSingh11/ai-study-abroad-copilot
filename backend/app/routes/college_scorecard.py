
import math
import time
import json
import os
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.catalog import University, FieldOfStudy

router = APIRouter(
    prefix="/api/integrations/college-scorecard",
    tags=["College Scorecard Integration"],
)

BASE_URL = "https://api.data.gov/ed/collegescorecard/v1/schools"

FIELDS = ",".join([
    "id",
    "school.name",
    "school.city",
    "school.state",
    "school.school_url",
    "school.ownership",
    "latest.school.degrees_awarded.highest",
])


def get_institution_type(ownership):
    ownership_types = {
        1: "Public University",
        2: "Private Nonprofit University",
        3: "Private For-Profit University",
    }

    try:
        return ownership_types.get(int(ownership))
    except (TypeError, ValueError):
        return None


def fetch_scorecard_data(api_key, page, per_page, state=None):
    params = {
        "api_key": api_key,
        "fields": FIELDS,
        "page": page,
        "per_page": per_page,
        "latest.school.degrees_awarded.highest": 4,
    }

    if state:
        params["school.state"] = state.upper()

    url = f"{BASE_URL}?{urlencode(params)}"
    request = Request(
        url,
        headers={"User-Agent": "AI-Study-Abroad-Copilot/1.0"},
    )

    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    except HTTPError as error:
        if error.code == 401:
            raise HTTPException(
                status_code=502,
                detail="College Scorecard rejected the API key. Check your backend .env file.",
            )
        if error.code == 429:
            raise HTTPException(
                status_code=429,
                detail="College Scorecard rate limit reached. Try again later.",
            )

        raise HTTPException(
            status_code=502,
            detail=f"College Scorecard API returned HTTP {error.code}.",
        )

    except (URLError, TimeoutError):
        raise HTTPException(
            status_code=502,
            detail="Could not connect to College Scorecard. Check your internet connection.",
        )

    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=502,
            detail="College Scorecard returned an unreadable response.",
        )


@router.post("/import")
def import_colleges(
    state: str | None = Query(default=None, min_length=2, max_length=2),
    page: int = Query(default=0, ge=0),
    per_page: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    api_key = os.getenv("COLLEGE_SCORECARD_API_KEY", "").strip()

    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="COLLEGE_SCORECARD_API_KEY is missing from backend/.env.",
        )

    payload = fetch_scorecard_data(
        api_key=api_key,
        page=page,
        per_page=per_page,
        state=state,
    )

    results = payload.get("results", [])
    metadata = payload.get("metadata", {})

    imported = 0
    enriched = 0
    skipped = 0

    try:
        for item in results:
            name = item.get("school.name")

            if not name:
                skipped += 1
                continue

            university = (
                db.query(University)
                .filter(
                    University.name == name,
                    University.country_code == "US",
                )
                .first()
            )

            city = item.get("school.city")
            state_value = item.get("school.state")
            website = item.get("school.school_url")
            ownership = item.get("school.ownership")
            institution_type = get_institution_type(ownership)

            if website and not website.startswith(("http://", "https://")):
                website = f"https://{website}"

            if university:
                changed = False

                if not university.state and state_value:
                    university.state = state_value
                    changed = True

                # Only enrich missing fields. Never overwrite existing data.
                if not university.city and city:
                    university.city = city
                    changed = True

                if not university.website_url and website:
                    university.website_url = website
                    changed = True

                if not university.institution_type and institution_type:
                    university.institution_type = institution_type
                    changed = True

                if changed:
                    enriched += 1
                else:
                    skipped += 1

            else:
                university = University(
                    name=name,
                    country="United States",
                    country_code="US",
                    city=city,
                    institution_type=institution_type,
                    website_url=website,
                    official_source_url="https://collegescorecard.ed.gov/data/",
                    last_verified_at=date.today(),
                    is_active=True,
                    state=state_value,
                )

                db.add(university)
                imported += 1

        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Import failed while saving records. No changes from this batch were committed.",
        )

    return {
        "message": "College Scorecard import completed.",
        "api_total_matching_records": metadata.get("total", 0),
        "page": page,
        "per_page": per_page,
        "records_received": len(results),
        "universities_imported": imported,
        "existing_universities_enriched": enriched,
        "records_skipped": skipped,
        "source": "U.S. Department of Education College Scorecard",
    }



def save_scorecard_batch(db, results):
    imported = 0
    enriched = 0
    skipped = 0

    for item in results:
        name = item.get("school.name")
        scorecard_id = item.get("id")

        if not name or not scorecard_id:
            skipped += 1
            continue

        # First match by the official institution ID.
        university = (
            db.query(University)
            .filter(
                University.college_scorecard_id == scorecard_id
            )
            .first()
        )

        # Fall back to name matching for existing records.
        if not university:
            university = (
                db.query(University)
                .filter(
                    University.name == name,
                    University.country_code == "US",
                )
                .first()
            )

        city = item.get("school.city")
        state = item.get("school.state")
        website = item.get("school.school_url")
        ownership = item.get("school.ownership")
        institution_type = get_institution_type(ownership)

        if website and not website.startswith(("http://", "https://")):
            website = f"https://{website}"

        if university:
            changed = False

            if not university.college_scorecard_id:
                university.college_scorecard_id = scorecard_id
                changed = True

            if not university.city and city:
                university.city = city
                changed = True

            if not university.state and state:
                university.state = state
                changed = True

            if not university.website_url and website:
                university.website_url = website
                changed = True

            if not university.institution_type and institution_type:
                university.institution_type = institution_type
                changed = True

            if changed:
                enriched += 1
            else:
                skipped += 1

        else:
            university = University(
                name=name,
                country="United States",
                country_code="US",
                city=city,
                state=state,
                college_scorecard_id=scorecard_id,
                institution_type=institution_type,
                website_url=website,
                official_source_url="https://collegescorecard.ed.gov/data/",
                last_verified_at=date.today(),
                is_active=True,
            )

            db.add(university)
            imported += 1

    return imported, enriched, skipped



@router.post("/import-all")
def import_all_colleges(
    state: str | None = Query(default=None, min_length=2, max_length=2),
    per_page: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    api_key = os.getenv("COLLEGE_SCORECARD_API_KEY", "").strip()

    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="COLLEGE_SCORECARD_API_KEY is missing from backend/.env.",
        )

    # Fetch the first page to discover the total number of records.
    first_payload = fetch_scorecard_data(
        api_key=api_key,
        page=0,
        per_page=per_page,
        state=state,
    )

    metadata = first_payload.get("metadata", {})
    total_records = int(metadata.get("total", 0))

    total_pages = math.ceil(total_records / per_page) if total_records else 0

    # Safety limit: do not run an unexpectedly huge import.
    if total_pages > 50:
        raise HTTPException(
            status_code=400,
            detail="This import exceeds the 50-page safety limit. Use smaller state-level imports.",
        )

    totals = {
        "universities_imported": 0,
        "existing_universities_enriched": 0,
        "records_skipped": 0,
        "records_received": 0,
        "pages_completed": 0,
    }

    for page in range(total_pages):
        try:
            if page == 0:
                payload = first_payload
            else:
                # Small pause to reduce the chance of hitting API rate limits.
                time.sleep(0.25)

                payload = fetch_scorecard_data(
                    api_key=api_key,
                    page=page,
                    per_page=per_page,
                    state=state,
                )

            results = payload.get("results", [])

            # Each page is its own transaction.
            # If a later page fails, earlier successful pages remain saved.
            imported, enriched, skipped = save_scorecard_batch(db, results)
            db.commit()

            totals["universities_imported"] += imported
            totals["existing_universities_enriched"] += enriched
            totals["records_skipped"] += skipped
            totals["records_received"] += len(results)
            totals["pages_completed"] += 1

        except HTTPException:
            db.rollback()
            raise

        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail=f"Database import failed on page {page}. Earlier completed pages were saved.",
            )

    return {
        "message": "College Scorecard bulk import completed.",
        "state_filter": state.upper() if state else "All states",
        "api_total_matching_records": total_records,
        "total_pages": total_pages,
        "per_page": per_page,
        **totals,
        "source": "U.S. Department of Education College Scorecard",
    }


US_STATES = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"
]


@router.post("/import-all-states")
def import_all_us_states(
    per_page: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    api_key = os.getenv("COLLEGE_SCORECARD_API_KEY", "").strip()

    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="COLLEGE_SCORECARD_API_KEY is missing from backend/.env.",
        )

    overall = {
        "universities_imported": 0,
        "existing_universities_enriched": 0,
        "records_skipped": 0,
        "records_received": 0,
        "pages_completed": 0,
    }

    state_results = []

    for state_code in US_STATES:
        try:
            first_payload = fetch_scorecard_data(
                api_key=api_key,
                page=0,
                per_page=per_page,
                state=state_code,
            )

            total_records = int(
                first_payload.get("metadata", {}).get("total", 0)
            )

            total_pages = (
                math.ceil(total_records / per_page)
                if total_records else 0
            )

            if total_pages > 50:
                raise HTTPException(
                    status_code=400,
                    detail=f"{state_code} exceeds the 50-page safety limit.",
                )

            state_totals = {
                "universities_imported": 0,
                "existing_universities_enriched": 0,
                "records_skipped": 0,
                "records_received": 0,
                "pages_completed": 0,
            }

            for page in range(total_pages):
                if page == 0:
                    payload = first_payload
                else:
                    time.sleep(0.25)
                    payload = fetch_scorecard_data(
                        api_key=api_key,
                        page=page,
                        per_page=per_page,
                        state=state_code,
                    )

                results = payload.get("results", [])

                imported, enriched, skipped = save_scorecard_batch(
                    db, results
                )

                db.commit()

                state_totals["universities_imported"] += imported
                state_totals["existing_universities_enriched"] += enriched
                state_totals["records_skipped"] += skipped
                state_totals["records_received"] += len(results)
                state_totals["pages_completed"] += 1

            for key in overall:
                overall[key] += state_totals[key]

            state_results.append({
                "state": state_code,
                "api_total_matching_records": total_records,
                **state_totals,
            })

            time.sleep(0.25)

        except HTTPException as error:
            db.rollback()
            raise HTTPException(
                status_code=error.status_code,
                detail={
                    "message": f"Import stopped while processing {state_code}.",
                    "reason": error.detail,
                    "completed_states": state_results,
                    "overall_totals": overall,
                },
            )

        except Exception as error:
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail={
                    "message": f"Database import failed while processing {state_code}.",
                    "reason": str(error),
                    "completed_states": state_results,
                    "overall_totals": overall,
                },
            )

    return {
        "message": "All 50 US state imports completed.",
        "states_processed": len(state_results),
        "overall_totals": overall,
        "state_results": state_results,
        "source": "U.S. Department of Education College Scorecard",
    }


def fetch_scorecard_institution_by_id(api_key: str, institution_id: int):
    """
    Look up one institution by its official College Scorecard ID.
    Deliberately does not apply the graduate-level filter used
    by the original bulk importer.
    """

    fields = ",".join([
        "id",
        "school.name",
        "school.city",
        "school.state",
        "school.school_url",
        "school.ownership",
    ])

    params = {
        "api_key": api_key,
        "id": institution_id,
        "fields": fields,
        "per_page": 1,
    }

    url = f"{BASE_URL}?{urlencode(params)}"

    request = Request(
        url,
        headers={"User-Agent": "AI-Study-Abroad-Copilot/1.0"},
    )

    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))

        results = payload.get("results", [])
        return results[0] if results else None

    except HTTPError as error:
        if error.code == 401:
            raise HTTPException(
                status_code=502,
                detail="College Scorecard rejected the API key.",
            )

        if error.code == 429:
            raise HTTPException(
                status_code=429,
                detail="College Scorecard rate limit reached.",
            )

        raise HTTPException(
            status_code=502,
            detail=f"College Scorecard returned HTTP {error.code}.",
        )

    except (URLError, TimeoutError):
        raise HTTPException(
            status_code=502,
            detail="Could not connect to College Scorecard.",
        )

    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=502,
            detail="College Scorecard returned an unreadable response.",
        )


@router.post("/reconcile-unmatched-fields")
def reconcile_unmatched_field_institutions(
    db: Session = Depends(get_db),
):
    """
    Find historical field-of-study records without a university link,
    retrieve their institutions by official Scorecard ID, and link them.
    """

    api_key = os.getenv("COLLEGE_SCORECARD_API_KEY", "").strip()

    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="COLLEGE_SCORECARD_API_KEY is missing from backend/.env.",
        )

    unmatched_ids = (
        db.query(FieldOfStudy.scorecard_institution_id)
        .filter(FieldOfStudy.university_id.is_(None))
        .distinct()
        .order_by(FieldOfStudy.scorecard_institution_id)
        .all()
    )

    totals = {
        "unmatched_institution_ids_found": len(unmatched_ids),
        "institutions_imported": 0,
        "existing_institutions_matched": 0,
        "field_records_linked": 0,
        "institutions_not_found": [],
    }

    for index, (institution_id,) in enumerate(unmatched_ids, start=1):
        try:
            # First, check whether this official ID is already present.
            university = (
                db.query(University)
                .filter(
                    University.college_scorecard_id == institution_id
                )
                .first()
            )

            if not university:
                item = fetch_scorecard_institution_by_id(
                    api_key,
                    institution_id,
                )

                if not item or not item.get("school.name"):
                    totals["institutions_not_found"].append(
                        institution_id
                    )
                    continue

                name = item["school.name"]
                city = item.get("school.city")
                state = item.get("school.state")
                website = item.get("school.school_url")
                ownership = item.get("school.ownership")

                if website and not website.startswith(("http://", "https://")):
                    website = f"https://{website}"

                institution_type = get_institution_type(ownership)

                # Reuse an existing manually imported record only
                # when it has no Scorecard ID assigned.
                university = (
                    db.query(University)
                    .filter(
                        University.name == name,
                        University.country_code == "US",
                        University.college_scorecard_id.is_(None),
                    )
                    .first()
                )

                if university:
                    university.college_scorecard_id = institution_id

                    if not university.city:
                        university.city = city

                    if not university.state:
                        university.state = state

                    if not university.website_url:
                        university.website_url = website

                    if not university.institution_type:
                        university.institution_type = institution_type

                    totals["existing_institutions_matched"] += 1

                else:
                    university = University(
                        name=name,
                        country="United States",
                        country_code="US",
                        state=state,
                        city=city,
                        college_scorecard_id=institution_id,
                        institution_type=institution_type,
                        website_url=website,
                        official_source_url=(
                            "https://collegescorecard.ed.gov/data/"
                        ),
                        last_verified_at=date.today(),

                        # Keep newly discovered institutions inactive
                        # until their current operating status is checked.
                        is_active=False,
                    )

                    db.add(university)
                    totals["institutions_imported"] += 1

                db.flush()

            # Link all historical field records for this institution.
            linked = (
                db.query(FieldOfStudy)
                .filter(
                    FieldOfStudy.scorecard_institution_id == institution_id,
                    FieldOfStudy.university_id.is_(None),
                )
                .update(
                    {"university_id": university.id},
                    synchronize_session=False,
                )
            )

            totals["field_records_linked"] += linked

            # Commit periodically so progress is preserved.
            if index % 25 == 0:
                db.commit()

            # Small pause to reduce API rate-limit risk.
            time.sleep(0.2)

        except HTTPException:
            db.rollback()
            raise

        except Exception as error:
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail=(
                    f"Reconciliation failed at institution ID "
                    f"{institution_id}: {str(error)}. "
                    f"Earlier committed batches were preserved."
                ),
            )

    db.commit()

    return {
        "message": "Historical institution reconciliation completed.",
        **totals,
        "source": "U.S. Department of Education College Scorecard",
        "note": (
            "Newly discovered institutions are inactive pending "
            "verification of their current operating status."
        ),
    }


@router.post("/recover-historical-institutions")
def recover_historical_institutions(
    db: Session = Depends(get_db),
):
    """
    Recover institutions that could not be retrieved from the API.
    Uses only names and IDs preserved in historical source records.
    """

    unmatched_ids = (
        db.query(FieldOfStudy.scorecard_institution_id)
        .filter(FieldOfStudy.university_id.is_(None))
        .distinct()
        .order_by(FieldOfStudy.scorecard_institution_id)
        .all()
    )

    totals = {
        "unmatched_ids_found": len(unmatched_ids),
        "historical_institutions_created": 0,
        "existing_institutions_reused": 0,
        "field_records_linked": 0,
        "records_skipped_missing_name": 0,
    }

    try:
        for index, (institution_id,) in enumerate(unmatched_ids, start=1):

            # Check whether this institution ID already exists.
            university = (
                db.query(University)
                .filter(
                    University.college_scorecard_id == institution_id
                )
                .first()
            )

            if not university:
                source_row = (
                    db.query(FieldOfStudy.raw_data)
                    .filter(
                        FieldOfStudy.scorecard_institution_id
                        == institution_id
                    )
                    .first()
                )

                raw_data = source_row[0] if source_row else None
                institution_name = (
                    raw_data.get("INSTNM")
                    if isinstance(raw_data, dict)
                    else None
                )

                if not institution_name:
                    totals["records_skipped_missing_name"] += 1
                    continue

                # Create a historical placeholder.
                # Do not invent city, state, website or current status.
                university = University(
                    name=institution_name,
                    country="United States",
                    country_code="US",
                    college_scorecard_id=institution_id,
                    official_source_url=(
                        "https://collegescorecard.ed.gov/data/"
                    ),
                    last_verified_at=None,
                    is_active=False,
                )

                db.add(university)
                db.flush()

                totals["historical_institutions_created"] += 1
            else:
                totals["existing_institutions_reused"] += 1

            # Link all currently unlinked historical records.
            linked = (
                db.query(FieldOfStudy)
                .filter(
                    FieldOfStudy.scorecard_institution_id
                    == institution_id,
                    FieldOfStudy.university_id.is_(None),
                )
                .update(
                    {"university_id": university.id},
                    synchronize_session=False,
                )
            )

            totals["field_records_linked"] += linked

            # Save progress periodically.
            if index % 25 == 0:
                db.commit()

        db.commit()

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Historical recovery failed: {str(error)}",
        )

    return {
        "message": "Historical institution recovery completed.",
        **totals,
        "note": (
            "Recovered institutions are inactive historical records. "
            "Their current operating status and programme availability "
            "have not been verified."
        ),
    }
