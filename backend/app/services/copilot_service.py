"""
Grounded conversational AI Study Abroad Copilot service.

Uses the student's saved profile and actual catalogue database records.
Does not invent universities, programmes, fees, deadlines, admission
requirements, scholarships, visa rules, or acceptance probabilities.
"""

import json
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import GEMINI_MODEL
from app.models.catalog import Programme, University
from app.services.ai_service import generate_ai_response
from app.services.university_service import (
    degree_matches,
    field_matches,
    recommend_universities,
)

MAX_RETRIEVED_PROGRAMMES = 8
MAX_HISTORY_MESSAGES = 8
MAX_HISTORY_CHARS_PER_MESSAGE = 1200


def build_student_context(student) -> dict:
    if student is None:
        return {
            "profile_available": False,
            "note": "No saved student profile was provided. Ask the student to complete their profile for personalized advice.",
        }

    return {
        "profile_available": True,
        "full_name": student.full_name,
        "current_degree": student.current_degree or "Not provided",
        "field_of_study": student.field_of_study or "Not provided",
        "current_university": student.university or "Not provided",
        "graduation_year": student.graduation_year if student.graduation_year is not None else "Not provided",
        "cgpa": student.cgpa if student.cgpa is not None else "Not provided",
        "cgpa_scale": "Not provided (do not assume or convert grading scale)",
        "target_degree": student.target_degree or "Not provided",
        "target_country": student.target_country or "Not provided",
        "budget": student.budget if student.budget is not None else "Not provided",
        "budget_currency": "INR" if student.budget is not None else "Not provided",
        "english_test": student.english_test or "Not provided",
        "english_score": student.english_score or "Not provided",
        "funding_type": student.funding_type or "Not provided",
    }


def build_catalogue_summary(db: Session) -> dict:
    rows = (
        db.query(
            University.country,
            University.country_code,
            func.count(Programme.id),
        )
        .join(University, Programme.university_id == University.id)
        .filter(
            Programme.is_active.is_(True),
            University.is_active.is_(True),
        )
        .group_by(University.country, University.country_code)
        .order_by(func.count(Programme.id).desc(), University.country)
        .all()
    )

    total_programmes = sum(row[2] for row in rows)
    return {
        "total_active_named_programmes": total_programmes,
        "available_countries_with_programmes": [
            {
                "country": row[0],
                "country_code": row[1],
                "active_programme_count": row[2],
            }
            for row in rows
        ],
        "note": (
            "Counts include only named active programmes in the database. "
            "Do not invent programmes or claim coverage for countries not listed."
        ),
    }


def _programme_row_to_context(programme: Programme) -> dict:
    university = programme.university
    return {
        "programme_id": programme.id,
        "university_id": university.id,
        "programme": programme.name,
        "university": university.name,
        "country": university.country,
        "city": university.city,
        "degree_level": programme.degree_level,
        "field_of_study": programme.field_of_study,
        "duration_months": programme.duration_months,
        "tuition_amount": float(programme.tuition_amount) if programme.tuition_amount is not None else None,
        "tuition_currency": programme.tuition_currency,
        "tuition_period": programme.tuition_period,
        "living_cost_amount": (
            float(programme.estimated_living_cost_amount)
            if programme.estimated_living_cost_amount is not None
            else None
        ),
        "living_cost_currency": programme.living_cost_currency,
        "living_cost_period": programme.living_cost_period,
        "minimum_gpa": float(programme.minimum_gpa) if programme.minimum_gpa is not None else None,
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
    }


def _to_reference(item: dict) -> dict:
    return {
        "programme_id": item["programme_id"],
        "university_id": item["university_id"],
        "programme": item["programme"],
        "university": item["university"],
        "country": item["country"],
        "degree_level": item["degree_level"],
        "field_of_study": item.get("field_of_study"),
        "tuition_amount": item.get("tuition_amount"),
        "tuition_currency": item.get("tuition_currency"),
        "tuition_period": item.get("tuition_period"),
        "application_deadline": item.get("application_deadline"),
        "official_program_url": item.get("official_program_url") or item.get("source_url"),
        "last_verified_at": item.get("last_verified_at"),
    }


def retrieve_relevant_programmes(
    student,
    message: str,
    db: Session,
    limit: int = MAX_RETRIEVED_PROGRAMMES,
) -> list[dict]:
    selected: list[dict] = []
    seen_ids: set[int] = set()

    # 1. Start with personalised recommendations when a profile exists.
    if student is not None:
        recs = recommend_universities(student, db)
        for rec in recs:
            if len(selected) >= limit:
                break
            pid = rec["programme_id"]
            if pid not in seen_ids:
                seen_ids.add(pid)
                selected.append(rec)

    # 2. Broaden across all active catalogue programmes when the user asks
    #    about other countries/alternatives or when fewer than `limit` matched.
    lower_msg = message.lower()
    broad_query = any(
        phrase in lower_msg
        for phrase in [
            "which countr",
            "other countr",
            "compare",
            "affordable",
            "alternative",
            "all programme",
            "all program",
            "outside",
            "anywhere",
        ]
    )

    if len(selected) < limit or broad_query:
        candidates = (
            db.query(Programme)
            .options(joinedload(Programme.university))
            .join(University, Programme.university_id == University.id)
            .filter(
                Programme.is_active.is_(True),
                University.is_active.is_(True),
            )
            .order_by(Programme.last_verified_at.desc().nullslast(), Programme.id)
            .all()
        )

        # Prefer field + degree matches across other countries first.
        for prog in candidates:
            if len(selected) >= limit:
                break
            if prog.id in seen_ids:
                continue
            if student is not None:
                if not degree_matches(student.target_degree, prog.degree_level):
                    continue
                if not field_matches(student.field_of_study, prog.field_of_study, prog.name):
                    continue
            seen_ids.add(prog.id)
            selected.append(_programme_row_to_context(prog))

        # Still empty? Include up to `limit` verified/active catalogue entries matching message terms.
        if not selected:
            msg_tokens = {tok for tok in lower_msg.split() if len(tok) > 3}
            for prog in candidates:
                if len(selected) >= limit:
                    break
                if prog.id in seen_ids:
                    continue
                haystack = " ".join(
                    filter(
                        None,
                        [
                            prog.name,
                            prog.field_of_study,
                            prog.university.name,
                            prog.university.country,
                        ],
                    )
                ).lower()
                if not msg_tokens or any(tok in haystack for tok in msg_tokens):
                    seen_ids.add(prog.id)
                    selected.append(_programme_row_to_context(prog))

    return selected


def build_copilot_prompt(
    student_context: dict,
    catalogue_summary: dict,
    retrieved_programmes: list[dict],
    history: list[dict],
    message: str,
) -> str:
    compact_history = [
        {
            "role": item["role"],
            "content": str(item["content"])[:MAX_HISTORY_CHARS_PER_MESSAGE],
        }
        for item in history[-MAX_HISTORY_MESSAGES:]
    ]

    compact_programmes = [
        {
            "programme": p.get("programme"),
            "university": p.get("university"),
            "country": p.get("country"),
            "city": p.get("city"),
            "degree_level": p.get("degree_level"),
            "field_of_study": p.get("field_of_study"),
            "duration_months": p.get("duration_months"),
            "tuition_amount": p.get("tuition_amount"),
            "tuition_currency": p.get("tuition_currency"),
            "tuition_period": p.get("tuition_period"),
            "living_cost_amount": p.get("living_cost_amount"),
            "living_cost_currency": p.get("living_cost_currency"),
            "living_cost_period": p.get("living_cost_period"),
            "minimum_gpa": p.get("minimum_gpa"),
            "academic_requirements": p.get("academic_requirements"),
            "language_test": p.get("language_test"),
            "language_minimum_score": p.get("language_minimum_score"),
            "language_requirements": p.get("language_requirements"),
            "intake": p.get("intake"),
            "application_deadline": p.get("application_deadline"),
            "official_program_url": p.get("official_program_url"),
            "source_url": p.get("source_url"),
            "last_verified_at": p.get("last_verified_at"),
            "programme_relevance": p.get("programme_relevance"),
            "academic_eligibility_evidence": p.get("academic_eligibility_evidence"),
            "financial_suitability": p.get("financial_suitability"),
            "missing_information": p.get("missing_information"),
        }
        for p in retrieved_programmes
    ]

    return f"""You are AI Study Abroad Copilot, a careful, honest postgraduate study-abroad assistant.

Answer the student's question using ONLY the provided student profile and catalogue context for any specific facts.

STUDENT PROFILE:
{json.dumps(student_context, indent=2, default=str)}

CATALOGUE COVERAGE SUMMARY:
{json.dumps(catalogue_summary, indent=2, default=str)}

RETRIEVED CATALOGUE PROGRAMMES ({len(compact_programmes)} records):
{json.dumps(compact_programmes, indent=2, default=str)}

CONVERSATION HISTORY:
{json.dumps(compact_history, indent=2)}

STUDENT QUESTION:
{message}

STRICT GROUNDING RULES:
1. Never invent universities, programmes, tuition fees, living costs, deadlines, admission requirements, scholarships, visa rules, exchange rates, rankings, or acceptance probabilities.
2. Clearly distinguish between:
   - **Catalogue Facts** (information directly present in the retrieved records above), and
   - **General Guidance** (general research or application-planning advice).
3. If required information (such as GPA scale, tuition, deadline, language score, or living cost) is missing or null in the catalogue, explicitly say it is unavailable.
4. Preserve original currencies and billing periods. Never compare INR budget directly against foreign-currency tuition without stating that verified conversion is unavailable.
5. Do not label programmes Safe, Match, or Reach, and do not predict admission chances.
6. Include official programme URLs only when provided in the supplied data.
7. Keep responses structured, concise, and helpful in Markdown with clear bullet points.
"""


def generate_copilot_reply(
    student,
    message: str,
    history: list[dict],
    db: Session,
    ai_fn=None,
) -> dict:
    student_context = build_student_context(student)
    catalogue_summary = build_catalogue_summary(db)
    retrieved_programmes = retrieve_relevant_programmes(student, message, db)

    prompt = build_copilot_prompt(
        student_context=student_context,
        catalogue_summary=catalogue_summary,
        retrieved_programmes=retrieved_programmes,
        history=history,
        message=message,
    )

    caller = ai_fn or generate_ai_response
    reply_text = caller(prompt)

    return {
        "status": "success",
        "reply": reply_text,
        "model": GEMINI_MODEL,
        "programme_references": [_to_reference(item) for item in retrieved_programmes],
        "context_summary": {
            "profile_used": student is not None,
            "student_name": student.full_name if student is not None else None,
            "programmes_retrieved": len(retrieved_programmes),
            "catalogue_active_programmes": catalogue_summary["total_active_named_programmes"],
        },
        "notice": (
            "Responses combine available catalogue facts with general AI guidance. "
            "They are not admission predictions. Always verify fees, requirements, and "
            "deadlines on official university websites."
        ),
    }
