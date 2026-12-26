"""
Honest, non-fabricating financial planning summary builder.

Only combines tuition and living costs when BOTH values exist and share the
same currency AND normalised billing period. Never invents exchange rates.
"""

from typing import Optional


def normalize_period(period: Optional[str]) -> Optional[str]:
    if not period:
        return None
    norm = " ".join(period.strip().lower().split())
    if norm in {"per year", "per academic year", "annual", "annually", "year", "academic year"}:
        return "per academic year"
    if norm in {"per semester", "semester", "per term"}:
        return "per semester"
    if norm in {"per month", "monthly", "month"}:
        return "per month"
    if norm in {"total", "total programme", "total program", "full programme", "full program"}:
        return "total programme"
    return norm


def compute_financial_summary(programme, student, shortlist_item=None) -> dict:
    tuition = float(programme.tuition_amount) if programme.tuition_amount is not None else None
    tuition_currency = programme.tuition_currency.upper() if programme.tuition_currency else None
    tuition_period_raw = programme.tuition_period
    tuition_period_norm = normalize_period(tuition_period_raw)

    living = (
        float(programme.estimated_living_cost_amount)
        if programme.estimated_living_cost_amount is not None
        else None
    )
    living_currency = programme.living_cost_currency.upper() if programme.living_cost_currency else None
    living_period_raw = programme.living_cost_period
    living_period_norm = normalize_period(living_period_raw)

    custom_label = shortlist_item.custom_cost_label if shortlist_item else None
    custom_amount = (
        float(shortlist_item.custom_cost_amount)
        if shortlist_item and shortlist_item.custom_cost_amount is not None
        else None
    )
    custom_currency = (
        shortlist_item.custom_cost_currency.upper()
        if shortlist_item and shortlist_item.custom_cost_currency
        else None
    )
    custom_period = shortlist_item.custom_cost_period if shortlist_item else None

    missing_items: list[str] = []
    if tuition is None or not tuition_currency:
        missing_items.append("Tuition amount and currency")
    elif not tuition_period_raw:
        missing_items.append("Tuition billing period")

    if living is None or not living_currency:
        missing_items.append("Estimated living cost and currency")
    elif not living_period_raw:
        missing_items.append("Living cost billing period")

    student_budget = float(student.budget) if student and student.budget is not None else None
    student_budget_currency = "INR" if student_budget is not None else None
    if student_budget is None:
        missing_items.append("Student budget")

    combined_cost: Optional[float] = None
    combined_currency: Optional[str] = None
    combined_period: Optional[str] = None

    if (tuition is None or not tuition_currency) and (living is None or not living_currency):
        compatibility_status = "both_missing"
        explanation = "Neither tuition nor estimated living cost is available in the catalogue."
    elif tuition is None or not tuition_currency:
        compatibility_status = "tuition_missing"
        explanation = "Tuition is unavailable, so a combined catalogue cost cannot be calculated."
    elif living is None or not living_currency:
        compatibility_status = "living_cost_missing"
        explanation = "Estimated living cost is unavailable, so a combined catalogue cost cannot be calculated."
    elif tuition_currency != living_currency:
        compatibility_status = "currency_mismatch"
        explanation = (
            f"Tuition ({tuition_currency}) and living cost ({living_currency}) use different currencies "
            "and cannot be added without a documented exchange rate."
        )
    elif not tuition_period_norm or not living_period_norm:
        compatibility_status = "period_missing"
        explanation = (
            "Billing period is missing for tuition or living cost, so they cannot be safely combined."
        )
    elif tuition_period_norm != living_period_norm:
        compatibility_status = "period_mismatch"
        explanation = (
            f"Tuition ({tuition_period_raw}) and living cost ({living_period_raw}) cover different periods "
            "and cannot be added without explicit normalization."
        )
    else:
        combined_cost = round(tuition + living, 2)
        combined_currency = tuition_currency
        combined_period = tuition_period_norm
        compatibility_status = "compatible"
        explanation = (
            f"Tuition and living cost share the same currency ({combined_currency}) and period "
            f"({combined_period})."
        )

    if student_budget is None:
        budget_comparison = False
        budget_note = "Student budget is not provided in the profile."
    elif combined_currency and combined_currency == student_budget_currency and combined_period == "total programme":
        budget_comparison = True
        budget_note = "Student budget and combined catalogue cost use the same currency and total-programme period."
    elif combined_currency and combined_currency != student_budget_currency:
        budget_comparison = False
        budget_note = (
            f"Student budget is in {student_budget_currency}; catalogue costs are in {combined_currency}. "
            "No exchange-rate conversion is performed."
        )
    elif tuition_currency and tuition_currency != student_budget_currency:
        budget_comparison = False
        budget_note = (
            f"Student budget is in {student_budget_currency}; tuition is in {tuition_currency}. "
            "No exchange-rate conversion is performed."
        )
    else:
        budget_comparison = False
        budget_note = (
            "Verified currency and period alignment are required before comparing against your total budget."
        )

    return {
        "tuition_amount": tuition,
        "tuition_currency": tuition_currency,
        "tuition_period": tuition_period_raw,
        "living_cost_amount": living,
        "living_cost_currency": living_currency,
        "living_cost_period": living_period_raw,
        "combined_catalogue_cost": combined_cost,
        "combined_currency": combined_currency,
        "combined_period": combined_period,
        "compatibility_status": compatibility_status,
        "explanation": explanation,
        "custom_cost_label": custom_label,
        "custom_cost_amount": custom_amount,
        "custom_cost_currency": custom_currency,
        "custom_cost_period": custom_period,
        "custom_cost_source": "user_estimate",
        "student_budget_amount": student_budget,
        "student_budget_currency": student_budget_currency,
        "student_budget_comparison_available": budget_comparison,
        "student_budget_note": budget_note,
        "missing_items": missing_items,
    }
