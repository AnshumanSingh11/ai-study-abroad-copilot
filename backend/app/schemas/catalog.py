
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.catalog_validation import (
    normalize_currency,
    validate_amount_currency_pair,
    validate_http_url,
    validate_non_negative_decimal,
    validate_positive_int,
)


def validate_optional_http_url(value: Optional[str]) -> Optional[str]:
    return validate_http_url(value, field_name="url", required=False)


# -------------------------
# UNIVERSITY SCHEMAS
# -------------------------

class UniversityBase(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    country: str
    country_code: str = Field(min_length=2, max_length=2)
    city: Optional[str] = None
    state: Optional[str] = None
    institution_type: Optional[str] = None
    website_url: Optional[str] = None
    official_source_url: Optional[str] = None
    last_verified_at: Optional[date] = None
    is_active: bool = True

    @field_validator("website_url", "official_source_url")
    @classmethod
    def check_university_urls(cls, value: Optional[str]) -> Optional[str]:
        return validate_optional_http_url(value)

    @field_validator("country_code")
    @classmethod
    def normalize_country_code(cls, value: str) -> str:
        return value.strip().upper()
    


class UniversityCreate(UniversityBase):
    pass


class UniversityResponse(UniversityBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# PROGRAMME SCHEMAS
# -------------------------

class ProgrammeBase(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    degree_level: str
    field_of_study: Optional[str] = None

    duration_months: Optional[int] = None

    tuition_amount: Optional[Decimal] = None
    tuition_currency: Optional[str] = None
    tuition_period: Optional[str] = None

    estimated_living_cost_amount: Optional[Decimal] = None
    living_cost_currency: Optional[str] = None
    living_cost_period: Optional[str] = None

    minimum_gpa: Optional[Decimal] = None
    academic_requirements: Optional[str] = None

    language_test: Optional[str] = None
    language_minimum_score: Optional[str] = None
    language_requirements: Optional[str] = None

    intake: Optional[str] = None
    application_deadline: Optional[date] = None

    official_program_url: Optional[str] = None
    source_url: Optional[str] = None
    last_verified_at: Optional[date] = None

    is_active: bool = True

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Programme name must be at least 2 characters.")
        return cleaned

    @field_validator("duration_months")
    @classmethod
    def check_duration(cls, value: Optional[int]) -> Optional[int]:
        return validate_positive_int(value, "duration_months")

    @field_validator("tuition_amount", "estimated_living_cost_amount", "minimum_gpa")
    @classmethod
    def check_non_negative_amounts(cls, value: Optional[Decimal]) -> Optional[Decimal]:
        return validate_non_negative_decimal(value, "amount")

    @field_validator("tuition_currency", "living_cost_currency")
    @classmethod
    def check_currencies(cls, value: Optional[str]) -> Optional[str]:
        return normalize_currency(value, "currency")

    @field_validator("official_program_url", "source_url")
    @classmethod
    def check_programme_urls(cls, value: Optional[str]) -> Optional[str]:
        return validate_optional_http_url(value)

    @model_validator(mode="after")
    def check_currency_pairs(self):
        validate_amount_currency_pair(self.tuition_amount, self.tuition_currency, "Tuition")
        validate_amount_currency_pair(
            self.estimated_living_cost_amount,
            self.living_cost_currency,
            "Living cost",
        )
        return self


class ProgrammeCreate(ProgrammeBase):
    university_id: int


class ProgrammeResponse(ProgrammeBase):
    id: int
    university_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DiscoveryProgrammeResponse(ProgrammeResponse):
    university: UniversityResponse


class DiscoveryFilterOptions(BaseModel):
    countries: list[str]
    degree_levels: list[str]
    currencies: list[str] = []


class PaginatedDiscoveryResponse(BaseModel):
    items: list[DiscoveryProgrammeResponse]
    total: int
    skip: int
    limit: int
    total_programmes: int
    total_universities: int
    filters: DiscoveryFilterOptions
