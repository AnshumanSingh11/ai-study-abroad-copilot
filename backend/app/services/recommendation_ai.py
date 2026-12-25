
import json

from app.services.ai_service import generate_ai_response


def explain_recommendations(student, recommendations):

    student_data = {
        "name": student.full_name,
        "current_degree": student.current_degree,
        "field_of_study": student.field_of_study,
        "current_university": student.university,
        "cgpa": student.cgpa,
        "target_degree": student.target_degree,
        "target_country": student.target_country,
        "budget_inr": student.budget,
        "english_test": student.english_test,
        "english_score": student.english_score,
    }

    prompt = f"""
You are an international education guidance assistant.

Analyse the supplied student profile and actual programme catalogue
records.

STUDENT PROFILE:
{json.dumps(student_data, indent=2)}

MATCHING PROGRAMMES:
{json.dumps(recommendations, indent=2, default=str)}

Write a useful student-friendly report with:

## 1. Student Profile Overview
Summarise the student's background and study goals.

## 2. Recommended Programmes
For each programme explain:
- Programme and university name.
- Country and location.
- Why it matches the student's stated field and degree preferences.
- Available academic requirements.
- Available tuition and living-cost information.
- Available English language requirements.
- Intake and application deadline, if supplied.
- Official programme link, if supplied.
- Important missing information.

## 3. Financial Considerations
Explain the supplied costs and their original currencies.

The student's budget is supplied in INR.
Do not compare foreign-currency costs directly with INR.
Do not invent exchange rates or total study costs.

## 4. Important Things to Verify
Identify academic eligibility, language requirements, tuition,
living costs and deadlines that need confirmation.

## 5. Suggested Next Steps
Suggest practical actions the student can take.

STRICT RULES:

- Use only information supplied in the student profile and catalogue.
- Never invent admission requirements or programme details.
- Never invent university rankings, acceptance rates, scholarships,
  employment outcomes or admission probabilities.
- Do not claim that the student is eligible unless the supplied
  requirements establish that clearly.
- A missing minimum GPA does not mean the student fails the requirement.
- A programme's presence in the catalogue does not guarantee that
  admissions are currently open.
- Do not call recommendations Safe, Match or Reach.
- Do not invent currency conversions.
- Clearly identify incomplete or unverified information.
- Do not describe a field-text match as proof of academic eligibility.
- Do not make up facts to fill gaps.

Return structured Markdown with clear headings and bullet points.
"""

    return generate_ai_response(prompt)
