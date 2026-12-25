
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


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


class ProgrammeCreate(ProgrammeBase):
    university_id: int


class ProgrammeResponse(ProgrammeBase):
    id: int
    university_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
