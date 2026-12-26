from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.models.catalog import Programme, University
from app.services.catalog_validation import normalize_programme_url, normalize_text


# Backwards-compatible alias used by older imports/tests
normalise_programme_url = normalize_programme_url


COUNTRY_ALIASES: dict[str, tuple[str, list[str]]] = {
    "usa": ("US", ["USA", "United States", "United States of America"]),
    "united states": ("US", ["USA", "United States", "United States of America"]),
    "united states of america": ("US", ["USA", "United States", "United States of America"]),
    "us": ("US", ["USA", "United States", "United States of America"]),
    "uk": ("GB", ["UK", "United Kingdom", "Great Britain"]),
    "united kingdom": ("GB", ["UK", "United Kingdom", "Great Britain"]),
    "great britain": ("GB", ["UK", "United Kingdom", "Great Britain"]),
    "gb": ("GB", ["UK", "United Kingdom", "Great Britain"]),
    "germany": ("DE", ["Germany", "Deutschland"]),
    "de": ("DE", ["Germany", "Deutschland"]),
    "france": ("FR", ["France"]),
    "fr": ("FR", ["France"]),
    "netherlands": ("NL", ["Netherlands", "The Netherlands", "Holland"]),
    "the netherlands": ("NL", ["Netherlands", "The Netherlands", "Holland"]),
    "nl": ("NL", ["Netherlands", "The Netherlands", "Holland"]),
    "ireland": ("IE", ["Ireland", "Republic of Ireland"]),
    "ie": ("IE", ["Ireland", "Republic of Ireland"]),
    "sweden": ("SE", ["Sweden"]),
    "se": ("SE", ["Sweden"]),
    "finland": ("FI", ["Finland"]),
    "fi": ("FI", ["Finland"]),
    "canada": ("CA", ["Canada"]),
    "ca": ("CA", ["Canada"]),
    "australia": ("AU", ["Australia"]),
    "au": ("AU", ["Australia"]),
}


# Broad, multi-discipline academic clusters for transparent relevance matching.
# These are NOT admission-eligibility rules and do not claim formal equivalency.
DISCIPLINE_CLUSTERS: dict[str, set[str]] = {
    "biological_and_environmental_sciences": {
        "biology",
        "biosciences",
        "biological sciences",
        "evolutionary biology",
        "ecology",
        "biodiversity",
        "conservation",
        "environmental biology",
        "environmental science",
        "environmental sciences",
        "wildlife",
        "conservation biology",
        "global change",
        "nature recovery",
        "botany",
        "zoology",
        "genetics",
        "microbiology",
        "biochemistry",
        "biotechnology",
        "biomedical",
        "biomedical sciences",
        "marine biology",
        "life sciences",
    },
    "computing_and_data": {
        "computer science",
        "computing",
        "informatics",
        "software engineering",
        "data science",
        "data analytics",
        "artificial intelligence",
        "machine learning",
        "cybersecurity",
        "information security",
        "information systems",
        "information technology",
        "computer engineering",
        "computational science",
    },
    "engineering": {
        "engineering",
        "mechanical engineering",
        "electrical engineering",
        "electronic engineering",
        "civil engineering",
        "chemical engineering",
        "aerospace engineering",
        "industrial engineering",
        "materials science",
        "materials engineering",
        "robotics",
        "mechatronics",
        "renewable energy",
    },
    "business_and_economics": {
        "business",
        "business administration",
        "management",
        "finance",
        "accounting",
        "economics",
        "econometrics",
        "marketing",
        "supply chain",
        "operations management",
        "entrepreneurship",
        "strategy",
        "international business",
        "business analytics",
    },
    "psychology_and_cognitive_sciences": {
        "psychology",
        "clinical psychology",
        "cognitive science",
        "neuroscience",
        "behavioral science",
        "behavioural science",
        "developmental psychology",
        "social psychology",
        "organizational psychology",
    },
    "social_sciences_and_policy": {
        "social sciences",
        "sociology",
        "political science",
        "international relations",
        "public policy",
        "public administration",
        "development studies",
        "geography",
        "anthropology",
        "criminology",
        "global studies",
    },
    "mathematics_and_physical_sciences": {
        "mathematics",
        "applied mathematics",
        "statistics",
        "actuarial science",
        "physics",
        "astrophysics",
        "chemistry",
        "earth sciences",
        "geology",
        "climate science",
    },
    "health_and_medicine": {
        "public health",
        "epidemiology",
        "health sciences",
        "medicine",
        "nursing",
        "pharmacy",
        "pharmacology",
        "nutrition",
        "healthcare management",
        "global health",
    },
    "law": {
        "law",
        "llm",
        "legal studies",
        "international law",
        "human rights law",
        "corporate law",
        "intellectual property",
    },
    "arts_humanities_and_media": {
        "history",
        "literature",
        "philosophy",
        "linguistics",
        "communication",
        "journalism",
        "media studies",
        "design",
        "architecture",
        "urban planning",
        "fine arts",
        "performing arts",
        "film studies",
    },
    "education": {
        "education",
        "educational leadership",
        "pedagogy",
        "curriculum",
        "teaching",
        "tesol",
    },
}

STOP_WORDS = {
    "and",
    "for",
    "the",
    "with",
    "from",
    "into",
    "studies",
    "science",
    "sciences",
    "applied",
    "master",
    "masters",
    "msc",
    "program",
    "programme",
    "degree",
}


# --------------------------------------------------
# Normalisation and matching
# --------------------------------------------------

def resolve_country_filter(country: Optional[str]) -> tuple[Optional[str], list[str]]:
    if not country:
        return None, []

    key = country.strip().lower()
    if key in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[key]

    return None, [country.strip()]


def normalise_country(country: Optional[str]) -> list[str]:
    _, aliases = resolve_country_filter(country)
    return aliases


def normalise_programme_name(name: Optional[str]) -> str:
    if not name:
        return ""
    return " ".join(name.lower().split())


def degree_matches(
    target_degree: Optional[str],
    degree_level: str,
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
        "llm",
        "mph",
    ]

    if any(term in target for term in masters_terms):
        return any(term in degree for term in masters_terms)

    if "phd" in target or "ph.d" in target or "doctor" in target:
        return (
            "phd" in degree
            or "ph.d" in degree
            or "doctor" in degree
        )

    if any(term in target for term in ["bachelor", "bsc", "b.sc", "ba"]):
        return any(term in degree for term in ["bachelor", "bsc", "b.sc", "ba"])

    return target in degree


def find_discipline_clusters(field_text: Optional[str]) -> set[str]:
    norm = normalize_text(field_text)
    if not norm:
        return set()

    matched_clusters: set[str] = set()
    padded = f" {norm} "

    for cluster_name, terms in DISCIPLINE_CLUSTERS.items():
        for term in terms:
            norm_term = normalize_text(term)
            if not norm_term:
                continue
            if norm == norm_term or f" {norm_term} " in padded:
                matched_clusters.add(cluster_name)
                break

    return matched_clusters


def get_significant_words(field_text: Optional[str]) -> set[str]:
    norm = normalize_text(field_text)
    return {
        word
        for word in norm.split()
        if len(word) > 2 and word not in STOP_WORDS
    }


def get_field_match_score(
    student_field: Optional[str],
    programme_field: Optional[str],
    programme_name: Optional[str] = None,
) -> tuple[Optional[float], str, str]:
    """
    Estimates textual & discipline-cluster field relevance.

    Returns (score, explanation, match_type).
    This is not a formal assessment of academic equivalency.
    """
    if not student_field:
        return None, "Student field of study is not provided in the profile.", "missing_student_field"

    candidate_field = (programme_field or "").strip()
    if not candidate_field and not programme_name:
        return None, "Programme field information is unavailable.", "missing_programme_field"

    student_norm = normalize_text(student_field)
    programme_norm = normalize_text(candidate_field)
    name_norm = normalize_text(programme_name)

    # 1. Exact or direct containment match on field_of_study
    if programme_norm and (
        student_norm == programme_norm
        or f" {student_norm} " in f" {programme_norm} "
        or f" {programme_norm} " in f" {student_norm} "
    ):
        return (
            100.0,
            f"Direct field match between '{student_field}' and '{candidate_field}'.",
            "direct_match",
        )

    # 2. Direct match in programme name when field_of_study is missing
    if not programme_norm and name_norm and (
        student_norm == name_norm or f" {student_norm} " in f" {name_norm} "
    ):
        return (
            90.0,
            f"Programme name '{programme_name}' directly matches '{student_field}'.",
            "name_match",
        )

    # 3. Significant non-generic keyword overlap
    student_words = get_significant_words(student_field)
    programme_words = get_significant_words(candidate_field or programme_name)
    shared_words = student_words.intersection(programme_words)

    if shared_words:
        return (
            80.0,
            f"Strong keyword overlap ({', '.join(sorted(shared_words))}) between '{student_field}' and '{candidate_field or programme_name}'.",
            "keyword_overlap",
        )

    # 4. Related academic discipline cluster match
    student_clusters = find_discipline_clusters(student_field)
    programme_clusters = find_discipline_clusters(candidate_field or programme_name)
    shared_clusters = student_clusters.intersection(programme_clusters)

    if shared_clusters:
        pretty = ", ".join(c.replace("_", " ").title() for c in sorted(shared_clusters))
        return (
            70.0,
            f"Related academic discipline match ({pretty}) between '{student_field}' and '{candidate_field or programme_name}'.",
            "related_discipline",
        )

    if not programme_norm:
        return None, "Programme field information is unavailable.", "missing_programme_field"

    return (
        0.0,
        f"'{candidate_field}' does not appear related to '{student_field}'.",
        "mismatch",
    )


def field_matches(
    student_field: Optional[str],
    programme_field: Optional[str],
    programme_name: Optional[str] = None,
) -> bool:
    score, _, _ = get_field_match_score(student_field, programme_field, programme_name)
    return score is None or score > 0


# --------------------------------------------------
# Profile-fit & explainable scoring
# --------------------------------------------------

def _collect_missing_information(student, programme) -> list[str]:
    missing: list[str] = []

    if not student.field_of_study:
        missing.append("Student field of study")
    if not student.target_degree:
        missing.append("Student target degree")
    if student.cgpa is None:
        missing.append("Student CGPA/GPA")
    missing.append("Student and programme GPA grading scales")

    if programme.minimum_gpa is None:
        missing.append("Programme minimum GPA")
    if not programme.academic_requirements:
        missing.append("Detailed academic requirements")
    if not programme.language_test and not programme.language_requirements:
        missing.append("English language requirements")
    if programme.tuition_amount is None or not programme.tuition_currency:
        missing.append("Tuition fee and currency")
    if programme.estimated_living_cost_amount is None or not programme.living_cost_currency:
        missing.append("Estimated living costs")
    if not programme.intake:
        missing.append("Intake period")
    if not programme.application_deadline:
        missing.append("Application deadline")
    if not programme.last_verified_at:
        missing.append("Verification date")
    if not programme.official_program_url:
        missing.append("Official programme URL")

    return missing


def calculate_profile_fit(student, programme) -> dict:
    """
    Calculates transparent, explainable profile compatibility and programme relevance.

    Overall profile-fit weights:
      - Academic eligibility evidence: 35% (unscored when GPA scales/minimums unavailable)
      - Field relevance: 40%
      - Degree compatibility: 25%

    overall_fit_score is ONLY published when data coverage reaches >= 75%.
    programme_relevance.score is published separately when degree and field data exist.
    Neither score is an admission probability.
    """
    weights = {
        "academic": 35,
        "field": 40,
        "degree": 25,
    }

    scores: dict[str, Optional[float]] = {}
    explanations: dict[str, str] = {}
    available_criteria: list[str] = []

    # Degree compatibility
    if student.target_degree:
        scores["degree"] = 100.0
        explanations["degree"] = (
            f"Target degree '{student.target_degree}' matches programme level '{programme.degree_level}'."
        )
        available_criteria.append("degree_compatibility")
    else:
        scores["degree"] = None
        explanations["degree"] = "Student target degree is not specified in the profile."

    # Field relevance (also accounts for related academic disciplines)
    field_score, field_explanation, field_match_type = get_field_match_score(
        student.field_of_study,
        programme.field_of_study,
        programme.name,
    )
    scores["field"] = field_score
    explanations["field"] = field_explanation
    if field_score is not None:
        available_criteria.append("field_relevance")

    # Academic eligibility evidence (never guessed without GPA scales and minimums)
    scores["academic"] = None
    if programme.minimum_gpa is None:
        academic_status = "minimum_gpa_unavailable"
        explanations["academic"] = (
            "Academic fit is not scored because the programme's minimum GPA requirement "
            "and comparable grading scales are unavailable. This is neither a pass nor a fail."
        )
    elif student.cgpa is None:
        academic_status = "student_gpa_unavailable"
        explanations["academic"] = (
            "Academic fit is not scored because the student's CGPA/GPA is not provided. "
            "This is neither a pass nor a fail."
        )
    else:
        academic_status = "grading_scale_unconfirmed"
        explanations["academic"] = (
            "Academic fit is not scored because student and programme GPA grading scales "
            "cannot be reliably converted or compared yet."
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

    if data_coverage >= minimum_coverage and available_weight > 0:
        overall_score = round(weighted_total / available_weight, 1)
    else:
        overall_score = None

    if data_coverage >= 75:
        confidence = "High"
    elif data_coverage >= 50:
        confidence = "Moderate"
    else:
        confidence = "Limited"

    if overall_score is None:
        fit_label = "Insufficient data for overall score"
    elif overall_score >= 80:
        fit_label = "Strong profile fit"
    elif overall_score >= 60:
        fit_label = "Moderate profile fit"
    else:
        fit_label = "Limited profile fit"

    # Separate programme relevance score (degree + field only)
    if scores["field"] is not None and scores["degree"] is not None:
        relevance_score = round(scores["field"] * 0.65 + scores["degree"] * 0.35, 1)
        relevance_coverage = 100
        relevance_confidence = "High"
    elif scores["field"] is not None:
        relevance_score = round(scores["field"], 1)
        relevance_coverage = 65
        relevance_confidence = "Moderate"
    else:
        relevance_score = None
        relevance_coverage = 35 if scores["degree"] is not None else 0
        relevance_confidence = "Limited"

    if relevance_score is None:
        relevance_label = "Insufficient field data"
    elif relevance_score >= 90:
        relevance_label = "Strong programme relevance"
    elif relevance_score >= 75:
        relevance_label = "Related programme relevance"
    else:
        relevance_label = "Partial programme relevance"

    return {
        "overall_fit_score": overall_score,
        "academic_fit_score": scores["academic"],
        "field_fit_score": scores["field"],
        "degree_fit_score": scores["degree"],
        "score_coverage": data_coverage,
        "score_confidence": confidence,
        "fit_label": fit_label,
        "score_breakdown": explanations,
        "available_scoring_criteria": available_criteria,
        "programme_relevance": {
            "score": relevance_score,
            "label": relevance_label,
            "match_type": field_match_type,
            "coverage": relevance_coverage,
            "confidence": relevance_confidence,
            "degree_fit_score": scores["degree"],
            "field_fit_score": scores["field"],
            "explanation": explanations["field"],
        },
        "academic_eligibility_evidence": {
            "status": academic_status,
            "academic_fit_score": scores["academic"],
            "minimum_gpa": (
                float(programme.minimum_gpa)
                if programme.minimum_gpa is not None
                else None
            ),
            "academic_requirements": programme.academic_requirements,
            "language_test": programme.language_test,
            "language_minimum_score": programme.language_minimum_score,
            "language_requirements": programme.language_requirements,
            "explanation": explanations["academic"],
        },
    }


# --------------------------------------------------
# Financial information
# --------------------------------------------------

def get_financial_fit(student, programme) -> dict:
    """
    Reports financial information without comparing incompatible
    currencies (such as INR budget vs EUR/GBP/USD/SEK tuition)
    or incompatible periods.
    """
    tuition = programme.tuition_amount
    currency = programme.tuition_currency
    period = programme.tuition_period

    living_cost = programme.estimated_living_cost_amount
    living_currency = programme.living_cost_currency
    living_period = programme.living_cost_period

    student_budget = student.budget
    student_currency = "INR" if student_budget is not None else None

    if tuition is None or not currency:
        return {
            "financial_fit": "Tuition information not provided.",
            "financial_comparison_available": False,
            "financial_suitability": {
                "status": "tuition_unavailable",
                "comparison_available": False,
                "tuition_amount": None,
                "tuition_currency": None,
                "tuition_period": None,
                "living_cost_amount": float(living_cost) if living_cost is not None else None,
                "living_cost_currency": living_currency,
                "living_cost_period": living_period,
                "student_budget_amount": student_budget,
                "student_budget_currency": student_currency,
                "explanation": "Tuition fee and currency are unavailable in the catalogue, so affordability cannot be assessed.",
            },
        }

    tuition_display = f"{currency} {float(tuition):,.2f}" + (f" per {period}" if period else "")

    if student_budget is None:
        status = "student_budget_unavailable"
        explanation = (
            f"Tuition is {tuition_display}. Student budget is not provided, so affordability cannot be compared."
        )
        comparison_available = False
    elif currency.upper() != (student_currency or "").upper():
        status = "currency_mismatch_not_compared"
        explanation = (
            f"Tuition is {tuition_display}. Student budget is recorded in {student_currency}, "
            "so no direct numerical comparison is performed without verified exchange rates and matching periods."
        )
        comparison_available = False
    elif not period:
        status = "period_unavailable"
        explanation = (
            f"Tuition is {tuition_display}, but the tuition billing period is unavailable "
            "for a reliable comparison against total study budget."
        )
        comparison_available = False
    else:
        status = "period_mismatch_not_compared"
        explanation = (
            f"Tuition is {tuition_display}. Total study budget ({student_currency} {float(student_budget):,.2f}) "
            "requires matching duration and living cost data before comparison."
        )
        comparison_available = False

    return {
        "financial_fit": explanation,
        "financial_comparison_available": comparison_available,
        "financial_suitability": {
            "status": status,
            "comparison_available": comparison_available,
            "tuition_amount": float(tuition),
            "tuition_currency": currency,
            "tuition_period": period,
            "living_cost_amount": float(living_cost) if living_cost is not None else None,
            "living_cost_currency": living_currency,
            "living_cost_period": living_period,
            "student_budget_amount": student_budget,
            "student_budget_currency": student_currency,
            "explanation": explanation,
        },
    }


def _build_recommendation_reasons(student, programme, university, profile_fit: dict) -> list[str]:
    reasons: list[str] = []

    if student.target_country:
        reasons.append(f"Located in your target destination: {university.country}.")
    if student.target_degree:
        reasons.append(
            f"Degree level '{programme.degree_level}' matches your target degree '{student.target_degree}'."
        )

    match_type = profile_fit["programme_relevance"]["match_type"]
    if match_type == "direct_match":
        reasons.append(
            f"Direct field match with '{student.field_of_study}'."
        )
    elif match_type == "name_match":
        reasons.append(
            f"Programme title matches your field of study '{student.field_of_study}'."
        )
    elif match_type == "keyword_overlap":
        reasons.append(
            f"Shares core subject terms with '{student.field_of_study}'."
        )
    elif match_type == "related_discipline":
        reasons.append(
            f"Belongs to a related academic discipline to '{student.field_of_study}'."
        )

    if programme.last_verified_at:
        reasons.append(f"Catalogue record last verified on {programme.last_verified_at.isoformat()}.")

    if programme.official_program_url:
        reasons.append("Official university programme link is available for verification.")

    return reasons


# --------------------------------------------------
# Duplicate programme handling
# --------------------------------------------------

def get_programme_completeness(record: dict) -> int:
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
        if record.get(field) is not None and record.get(field) != ""
    )


def deduplicate_recommendations(recommendations: list[dict]) -> list[dict]:
    """
    Removes duplicate programme entries from recommendation output without
    deleting any database records. The most complete record is retained.
    """
    unique_records: dict[tuple, dict] = {}

    for record in recommendations:
        university_id = record["university_id"]
        programme_url = normalize_programme_url(record.get("official_program_url"))

        if programme_url:
            key = (university_id, "url", programme_url)
        else:
            key = (
                university_id,
                "name",
                normalise_programme_name(record.get("programme")),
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
            if record.get("last_verified_at") and not existing.get("last_verified_at"):
                unique_records[key] = record

    return list(unique_records.values())


# --------------------------------------------------
# Recommendation engine
# --------------------------------------------------

def recommend_universities(student, db: Session):
    """
    Returns active catalogue programmes filtered by country, degree, and
    field/related academic discipline with transparent, explainable scoring.

    Recommendations are NOT admission predictions.
    """
    query = (
        db.query(Programme)
        .options(joinedload(Programme.university))
        .join(University, Programme.university_id == University.id)
        .filter(
            Programme.is_active.is_(True),
            University.is_active.is_(True),
        )
    )

    country_code, aliases = resolve_country_filter(student.target_country)
    if country_code or aliases:
        conditions = []
        if country_code:
            conditions.append(University.country_code == country_code)
        if aliases:
            conditions.append(University.country.in_(aliases))
        query = query.filter(or_(*conditions))

    programmes = query.all()
    recommendations: list[dict] = []

    for programme in programmes:
        university = programme.university

        if not degree_matches(student.target_degree, programme.degree_level):
            continue

        if not field_matches(student.field_of_study, programme.field_of_study, programme.name):
            continue

        profile_fit = calculate_profile_fit(student, programme)
        financial = get_financial_fit(student, programme)
        missing_info = _collect_missing_information(student, programme)
        reasons = _build_recommendation_reasons(student, programme, university, profile_fit)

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

            "missing_information": missing_info,
            "recommendation_reasons": reasons,

            "academic_fit": (
                "Requirement available for review (GPA scale comparison unavailable)"
                if programme.minimum_gpa is not None or programme.academic_requirements
                else "Requirements not provided"
            ),

            "demo_data": False,
        })

    recommendations = deduplicate_recommendations(recommendations)

    # Sort by: overall_fit_score (when present), then programme_relevance.score,
    # then verified date presence, then completeness.
    recommendations.sort(
        key=lambda item: (
            item["overall_fit_score"] is None,
            -(item["overall_fit_score"] or 0),
            item["programme_relevance"]["score"] is None,
            -(item["programme_relevance"]["score"] or 0),
            item["last_verified_at"] is None,
            -get_programme_completeness(item),
        )
    )

    return recommendations
