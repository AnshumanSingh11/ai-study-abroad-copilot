
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.profile import StudentProfile
from app.services.university_service import recommend_universities
from app.services.recommendation_ai import explain_recommendations

router = APIRouter(
    prefix="/api/recommendations",
    tags=["University Advisor"]
)


def get_student(profile_id: int, db: Session):
    student = (
        db.query(StudentProfile)
        .filter(StudentProfile.id == profile_id)
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student profile not found."
        )

    return student


@router.get("/{profile_id}")
def get_recommendations(
    profile_id: int,
    db: Session = Depends(get_db)
):
    student = get_student(profile_id, db)

    recommendations = recommend_universities(student, db)

    return {
        "student": student.full_name,
        "target_country": student.target_country,
        "target_degree": student.target_degree,
        "field_of_study": student.field_of_study,
        "recommendation_count": len(recommendations),
        "recommendations": recommendations,
        "notice": (
            "Recommendations are based on available catalogue data. "
            "They are not admission predictions. Missing requirements "
            "and costs must be verified with the university."
        )
    }


@router.get("/{profile_id}/analysis")
def analyze_recommendations(
    profile_id: int,
    db: Session = Depends(get_db)
):
    student = get_student(profile_id, db)

    recommendations = recommend_universities(student, db)

    if not recommendations:
        return {
            "status": "success",
            "student": student.full_name,
            "analysis": (
                "No programmes matched the current country, degree "
                "and field preferences. Try broadening your search."
            )
        }

    try:
        analysis = explain_recommendations(
            student,
            recommendations
        )

        return {
            "status": "success",
            "student": student.full_name,
            "analysis": analysis
        }

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"AI analysis failed: {str(error)}"
        )
