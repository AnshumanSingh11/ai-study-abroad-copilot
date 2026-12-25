
from sqlalchemy import Column, Integer, String, Float
from app.database import Base


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, index=True)

    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)

    current_degree = Column(String, nullable=True)
    field_of_study = Column(String, nullable=True)
    university = Column(String, nullable=True)
    graduation_year = Column(Integer, nullable=True)
    cgpa = Column(Float, nullable=True)

    target_degree = Column(String, nullable=True)
    target_country = Column(String, nullable=True)
    budget = Column(Float, nullable=True)

    english_test = Column(String, nullable=True)
    english_score = Column(String, nullable=True)

    funding_type = Column(String, nullable=True)
