from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.catalog_validation import (
    normalize_currency,
    validate_amount_currency_pair,
    validate_non_negative_decimal,
)


class ShortlistCreate(BaseModel):
    profile_id: int
    programme_id: int
    notes: Optional[str] = Field(default=None, max_length=2000)

    custom_cost_label: Optional[str] = Field(default=None, max_length=150)
    custom_cost_amount: Optional[Decimal] = None
    custom_cost_currency: Optional[str] = None
    custom_cost_period: Optional[str] = Field(default=None, max_length=30)

    @field_validator("custom_cost_amount")
    @classmethod
    def check_amount(cls, value: Optional[Decimal]) -> Optional[Decimal]:
        return validate_non_negative_decimal(value, "custom_cost_amount")

    @field_validator("custom_cost_currency")
    @classmethod
    def check_currency(cls, value: Optional[str]) -> Optional[str]:
        return normalize_currency(value, "custom_cost_currency")

    @model_validator(mode="after")
    def check_pair(self):
        validate_amount_currency_pair(
            self.custom_cost_amount,
            self.custom_cost_currency,
            "Additional estimated cost",
        )
        return self


class ShortlistUpdate(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=2000)

    custom_cost_label: Optional[str] = Field(default=None, max_length=150)
    custom_cost_amount: Optional[Decimal] = None
    custom_cost_currency: Optional[str] = None
    custom_cost_period: Optional[str] = Field(default=None, max_length=30)

    @field_validator("custom_cost_amount")
    @classmethod
    def check_amount(cls, value: Optional[Decimal]) -> Optional[Decimal]:
        return validate_non_negative_decimal(value, "custom_cost_amount")

    @field_validator("custom_cost_currency")
    @classmethod
    def check_currency(cls, value: Optional[str]) -> Optional[str]:
        return normalize_currency(value, "custom_cost_currency")

    @model_validator(mode="after")
    def check_pair(self):
        validate_amount_currency_pair(
            self.custom_cost_amount,
            self.custom_cost_currency,
            "Additional estimated cost",
        )
        return self


class FinancialSummary(BaseModel):
    tuition_amount: Optional[float] = None
    tuition_currency: Optional[str] = None
    tuition_period: Optional[str] = None

    living_cost_amount: Optional[float] = None
    living_cost_currency: Optional[str] = None
    living_cost_period: Optional[str] = None

    combined_catalogue_cost: Optional[float] = None
    combined_currency: Optional[str] = None
    combined_period: Optional[str] = None
    compatibility_status: str
    explanation: str

    custom_cost_label: Optional[str] = None
    custom_cost_amount: Optional[float] = None
    custom_cost_currency: Optional[str] = None
    custom_cost_period: Optional[str] = None
    custom_cost_source: str = "user_estimate"

    student_budget_amount: Optional[float] = None
    student_budget_currency: Optional[str] = None
    student_budget_comparison_available: bool = False
    student_budget_note: str

    missing_items: list[str]


class ShortlistProgrammeDetails(BaseModel):
    id: int
    name: str
    degree_level: str
    field_of_study: Optional[str] = None
    duration_months: Optional[int] = None
    intake: Optional[str] = None
    application_deadline: Optional[date] = None
    official_program_url: Optional[str] = None
    source_url: Optional[str] = None
    last_verified_at: Optional[date] = None
    university_id: int
    university_name: str
    country: str
    city: Optional[str] = None


class ShortlistItemResponse(BaseModel):
    id: int
    profile_id: int
    programme_id: int
    notes: Optional[str] = None
    custom_cost_label: Optional[str] = None
    custom_cost_amount: Optional[float] = None
    custom_cost_currency: Optional[str] = None
    custom_cost_period: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    programme: ShortlistProgrammeDetails
    financial_summary: FinancialSummary

    model_config = ConfigDict(from_attributes=True)
