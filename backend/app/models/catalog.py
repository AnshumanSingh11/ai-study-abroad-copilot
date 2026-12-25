
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class University(Base):
    __tablename__ = "universities"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(255), nullable=False, index=True)
    country = Column(String(100), nullable=False, index=True)
    country_code = Column(String(2), nullable=False, index=True)
    state = Column(String(100), nullable=True, index=True)
    city = Column(String(150), nullable=True)

    # External institution identifier from College Scorecard.
    college_scorecard_id = Column(
        Integer,
        unique=True,
        nullable=True,
        index=True,
    )

    institution_type = Column(String(100), nullable=True)
    website_url = Column(String(500), nullable=True)
    official_source_url = Column(String(500), nullable=True)

    last_verified_at = Column(Date, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    programmes = relationship(
        "Programme",
        back_populates="university",
        cascade="all, delete-orphan",
    )

    fields_of_study = relationship(
        "FieldOfStudy",
        back_populates="university",
    )


class Programme(Base):
    __tablename__ = "programmes"

    __table_args__ = (
        UniqueConstraint(
            "university_id",
            "name",
            "degree_level",
            name="uq_university_programme_degree",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    university_id = Column(
        Integer,
        ForeignKey("universities.id"),
        nullable=False,
        index=True,
    )

    name = Column(String(255), nullable=False, index=True)
    degree_level = Column(String(50), nullable=False)
    field_of_study = Column(String(150), nullable=True)

    duration_months = Column(Integer, nullable=True)

    # Store original amounts and currencies. Never store only INR.
    tuition_amount = Column(Numeric(12, 2), nullable=True)
    tuition_currency = Column(String(3), nullable=True)
    tuition_period = Column(String(30), nullable=True)

    estimated_living_cost_amount = Column(Numeric(12, 2), nullable=True)
    living_cost_currency = Column(String(3), nullable=True)
    living_cost_period = Column(String(30), nullable=True)

    minimum_gpa = Column(Numeric(4, 2), nullable=True)
    academic_requirements = Column(Text, nullable=True)

    language_test = Column(String(50), nullable=True)
    language_minimum_score = Column(String(50), nullable=True)
    language_requirements = Column(Text, nullable=True)

    intake = Column(String(100), nullable=True)
    application_deadline = Column(Date, nullable=True)

    official_program_url = Column(String(500), nullable=True)
    source_url = Column(String(500), nullable=True)
    last_verified_at = Column(Date, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    university = relationship(
        "University",
        back_populates="programmes",
    )



class FieldOfStudy(Base):
    __tablename__ = "fields_of_study"

    __table_args__ = (
        UniqueConstraint(
            "scorecard_institution_id",
            "cip_code",
            "credential_level",
            name="uq_scorecard_field_credential",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    # Link to our University table where a matching institution exists.
    university_id = Column(
        Integer,
        ForeignKey("universities.id"),
        nullable=True,
        index=True,
    )

    # College Scorecard institution identifier (UNITID).
    scorecard_institution_id = Column(
        Integer,
        nullable=False,
        index=True,
    )

    opeid6 = Column(String(10), nullable=True)

    cip_code = Column(String(20), nullable=False, index=True)
    cip_title = Column(String(255), nullable=True)

    credential_level = Column(Integer, nullable=False, index=True)
    credential_description = Column(String(100), nullable=True)

    institution_control = Column(String(50), nullable=True)
    is_main_campus = Column(Boolean, nullable=True)

    # Completion counts from the two source reporting columns.
    completions_year_1 = Column(Integer, nullable=True)
    completions_year_2 = Column(Integer, nullable=True)

    # Historical outcome indicators.
    median_earnings_1yr = Column(Numeric(12, 2), nullable=True)
    median_debt_graduate = Column(Numeric(12, 2), nullable=True)

    # Preserve the original source row for future analysis.
    raw_data = Column(JSON, nullable=True)

    source_dataset = Column(
        String(150),
        default="College Scorecard Field of Study",
        nullable=False,
    )

    imported_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    university = relationship(
        "University",
        back_populates="fields_of_study",
    )
