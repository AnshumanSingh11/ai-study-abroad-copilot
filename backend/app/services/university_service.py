
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy.orm import Session, joinedload

from app.models.catalog import Programme


COUNTRY_ALIASES = {
    "usa": ["USA", "United States", "United States of America"],
    "united states": ["USA", "United States", "United States of America"],
    "uk": ["UK", "United Kingdom", "Great Britain"],
    "united kingdom": ["UK", "United Kingdom", "Great Britain"],
}


# --------------------------------------------------
# Normalisation and matching
# --------------------------------------------------

def normalise_country(country: str | None) -> list[str]:
    if not country:
        return []

    key = country.strip().lower()

    for canonical, aliases in COUNTRY_ALIASES.items():
        if key == canonical or key in [a.lower() for a in aliases]:
            return aliases

    return [country.strip()]


def normalise_programme_url(url: str | None) -> str | None:
    """
    Normalises programme URLs so equivalent URLs can be
    recognised as duplicate catalogue records.
    """

    if not url:
        return None

    try:
        parsed = urlsplit(url.strip())

        if not parsed.netloc:
            return url.strip().rstrip("/").lower()

        hostname = parsed.netloc.lower()

        if hostname.startswith("www."):
            hostname = hostname[4:]

        path = parsed.path.rstrip("/").lower()

        # Ignore query strings and fragments because they
        # commonly contain tracking parameters.
        return urlunsplit((
            parsed.scheme.lower() or "https",
            hostname,
            path,
            "",
            ""
        ))

    except Exception:
        return url.strip().rstrip("/").lower()


def normalise_programme_name(name: str | None) -> str:
    if not name:
        return ""

    return " ".join(name.lower().split())


def degree_matches(
    target_degree: str | None,
    degree_level: str
) -> bool:
    if not target_degree:
        return True

    target = target_degree.lower().strip()
    degree = degree_level.lower().strip()

    masters_terms = [
        "master",
        "msc",
        "m.sc",
        "ms",
        "m.s",
        "ma",
        "m.a",
        "mba",
        "meng",
        "m.eng",
        "mtech",
        "m.tech",
    ]

    if any(term in target for term in masters_terms):
        return any(term in degree for term in masters_terms)

    if "phd" in target or "ph.d" in target:
        return (
            "phd" in degree
            or "ph.d" in degree
            or "doctor" in degree
        )

    if any(
        term in target
        for term in ["bachelor", "bsc", "b.sc", "ba"]
    ):
        return any(
            term in degree
            for term in ["bachelor", "bsc", "b.sc", "ba"]
        )

    return target in degree


def get_field_match_score(
    student_field: str | None,
    programme_field: str | None
) -> tuple[float | None, str]:
    """
    Estimates textual field relevance.

    This is not a formal assessment of academic equivalency.
    """

    if not student_field or not programme_field:
        return None, "Field information unavailable"

    student_value = student_field.lower().strip()
    programme_value = programme_field.lower().strip()

    if (
        student_value == programme_value
        or student_value in programme_value
        or programme_value in student_value
    ):
        return 100.0, "Strong field match"

    student_words = {
        word
        for word in student_value.replace("-", " ").split()
        if len(word) > 2
    }

    programme_words = {
        word
        for word in programme_value.replace("-", " ").split()
        if len(word) > 2
    }

    if student_words.intersection(programme_words):
        return 65.0, "Partial field match"

    return 0.0, "Field mismatch"


def field_matches(
    student_field: str | None,
    programme_field: str | None
) -> bool:
    score, _ = get_field_match_score(
        student_field,
        programme_field
    )

    return score is None or score > 0


# --------------------------------------------------
# Profile-fit scoring
# --------------------------------------------------

def calculate_profile_fit(
    student,
    programme
) -> dict:
    """
    Calculates transparent profile compatibility.

    Weights:
    Academic compatibility: 35%
    Field relevance: 40%
    Degree compatibility: 25%

    Overall score is only published when data coverage
    reaches at least 75%.

    This is not an admission probability.
    """

    weights = {
        "academic": 35,
        "field": 40,
        "degree": 25,
    }

    scores = {}
    explanations = {}

    # Degree compatibility
    scores["degree"] = 100.0
    explanations["degree"] = (
        "Target degree matches the programme level."
    )

    # Field relevance
    field_score, field_explanation = get_field_match_score(
        student.field_of_study,
        programme.field_of_study
    )

    scores["field"] = field_score
    explanations["field"] = field_explanation

    # Academic compatibility
    # GPA scales are not currently available.
    scores["academic"] = None
    explanations["academic"] = (
        "Academic compatibility cannot be evaluated reliably. "
        "Student and programme GPA grading scales must be available."
    )

    available_weight = sum(
        weights[key]
        for key, score in scores.items()
        if score is not None
    )

    weighted_total = sum(
        score * weights[key]
        for key, score in scores.items()
        if score is not None
    )

    data_coverage = available_weight
    minimum_coverage = 75

    if data_coverage >= minimum_coverage:
        overall_score = round(
            weighted_total / available_weight,
            1
        )
    else:
        overall_score = None

    if data_coverage >= 75:
        confidence = "High"
    elif data_coverage >= 50:
        confidence = "Moderate"
    else:
        confidence = "Limited"

    if overall_score is None:
        fit_label = "Insufficient data"
    elif overall_score >= 80:
        fit_label = "Strong profile fit"
    elif overall_score >= 60:
        fit_label = "Moderate profile fit"
    else:
        fit_label = "Limited profile fit"

    return {
        "overall_fit_score": overall_score,
        "academic_fit_score": scores["academic"],
        "field_fit_score": scores["field"],
        "degree_fit_score": scores["degree"],
        "score_coverage": data_coverage,
        "score_confidence": confidence,
        "fit_label": fit_label,
        "score_breakdown": explanations,
    }


# --------------------------------------------------
# Financial information
# --------------------------------------------------

def get_financial_fit(programme) -> dict:
    """
    Reports financial information without comparing
    incompatible currencies or time periods.
    """

    tuition = programme.tuition_amount
    currency = programme.tuition_currency
    period = programme.tuition_period

    if tuition is None or not currency:
        return {
            "financial_fit": "Tuition information not provided",
            "financial_comparison_available": False,
        }

    return {
        "financial_fit": (
            f"Tuition available: {currency} {float(tuition):,.2f}"
            + (f" per {period}" if period else "")
            + ". Currency and budget comparison required."
        ),
        "financial_comparison_available": False,
    }


# --------------------------------------------------
# Duplicate programme handling
# --------------------------------------------------

def get_programme_completeness(record: dict) -> int:
    """
    Counts useful populated fields.

    The most complete record is retained when duplicate
    catalogue entries refer to the same programme.
    """

    fields = [
        "programme",
        "degree_level",
        "field_of_study",
        "duration_months",
        "tuition_amount",
        "tuition_currency",
        "living_cost_amount",
        "living_cost_currency",
        "minimum_gpa",
        "academic_requirements",
        "language_test",
        "language_minimum_score",
        "language_requirements",
        "intake",
        "application_deadline",
        "official_program_url",
        "source_url",
        "last_verified_at",
    ]

    return sum(
        1
        for field in fields
        if record.get(field) is not None
        and record.get(field) != ""
    )


def deduplicate_recommendations(
    recommendations: list[dict]
) -> list[dict]:
    """
    Removes duplicate programme records.

    Primary duplicate key:
    University ID + normalised official programme URL.

    Fallback duplicate key:
    University ID + normalised programme name.

    The most complete record is retained.
    """

    unique_records = {}

    for record in recommendations:
        university_id = record["university_id"]

        programme_url = normalise_programme_url(
            record.get("official_program_url")
        )

        if programme_url:
            key = (
                university_id,
                "url",
                programme_url
            )
        else:
            key = (
                university_id,
                "name",
                normalise_programme_name(
                    record.get("programme")
                )
            )

        existing = unique_records.get(key)

        if existing is None:
            unique_records[key] = record
            continue

        existing_score = get_programme_completeness(existing)
        new_score = get_programme_completeness(record)

        if new_score > existing_score:
            unique_records[key] = record

        elif new_score == existing_score:
            # Prefer the record with a verification date
            # when both records have equal completeness.
            if (
                record.get("last_verified_at")
                and not existing.get("last_verified_at")
            ):
                unique_records[key] = record

    return list(unique_records.values())


# --------------------------------------------------
# Recommendation engine
# --------------------------------------------------

def recommend_universities(student, db: Session):
    """
    Returns active catalogue programmes filtered by
    country, degree and field, with transparent profile-fit
    scoring and financial information.

    Duplicate catalogue records are removed before ranking.
    """

    query = (
        db.query(Programme)
        .options(joinedload(Programme.university))
        .join(Programme.university)
        .filter(
            Programme.is_active.is_(True),
            Programme.university.has(is_active=True),
        )
    )

    countries = normalise_country(student.target_country)

    if countries:
        query = query.filter(
            Programme.university.has(
                Programme.university.property.mapper.class_.country.in_(
                    countries
                )
            )
        )

    programmes = query.all()

    recommendations = []

    for programme in programmes:
        university = programme.university

        if not degree_matches(
            student.target_degree,
            programme.degree_level
        ):
            continue

        if not field_matches(
            student.field_of_study,
            programme.field_of_study
        ):
            continue

        profile_fit = calculate_profile_fit(
            student,
            programme
        )

        financial = get_financial_fit(programme)

        recommendations.append({
            "programme_id": programme.id,
            "university_id": university.id,

            "programme": programme.name,
            "degree_level": programme.degree_level,
            "field_of_study": programme.field_of_study,
            "duration_months": programme.duration_months,

            "university": university.name,
            "country": university.country,
            "city": university.city,

            "tuition_amount": (
                float(programme.tuition_amount)
                if programme.tuition_amount is not None
                else None
            ),
            "tuition_currency": programme.tuition_currency,
            "tuition_period": programme.tuition_period,

            "living_cost_amount": (
                float(programme.estimated_living_cost_amount)
                if programme.estimated_living_cost_amount is not None
                else None
            ),
            "living_cost_currency": programme.living_cost_currency,
            "living_cost_period": programme.living_cost_period,

            "minimum_gpa": (
                float(programme.minimum_gpa)
                if programme.minimum_gpa is not None
                else None
            ),
            "academic_requirements": programme.academic_requirements,

            "language_test": programme.language_test,
            "language_minimum_score": programme.language_minimum_score,
            "language_requirements": programme.language_requirements,

            "intake": programme.intake,
            "application_deadline": (
                programme.application_deadline.isoformat()
                if programme.application_deadline
                else None
            ),

            "official_program_url": programme.official_program_url,
            "source_url": programme.source_url,
            "last_verified_at": (
                programme.last_verified_at.isoformat()
                if programme.last_verified_at
                else None
            ),

            **profile_fit,
            **financial,

            "academic_fit": (
                "Requirement available for review"
                if programme.minimum_gpa is not None
                or programme.academic_requirements
                else "Requirements not provided"
            ),

            "demo_data": False,
        })

    # Remove duplicate catalogue entries.
    recommendations = deduplicate_recommendations(
        recommendations
    )

    # Rank programmes by profile-fit score.
    # Missing scores are placed after scored programmes.
    recommendations.sort(
        key=lambda item: (
            item["overall_fit_score"] is None,
            -(item["overall_fit_score"] or 0),
        )
    )

    return recommendations
