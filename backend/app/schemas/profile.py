
from pydantic import BaseModel, ConfigDict, EmailStr
from typing import Optional


class ProfileCreate(BaseModel):
    full_name: str
    email: EmailStr

    current_degree: Optional[str] = None
    field_of_study: Optional[str] = None
    university: Optional[str] = None
    graduation_year: Optional[int] = None
    cgpa: Optional[float] = None

    target_degree: Optional[str] = None
    target_country: Optional[str] = None
    budget: Optional[float] = None

    english_test: Optional[str] = None
    english_score: Optional[str] = None

    funding_type: Optional[str] = None


class ProfileResponse(ProfileCreate):
    id: int

    model_config = ConfigDict(from_attributes=True)
