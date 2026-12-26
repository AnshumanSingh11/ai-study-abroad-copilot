from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class ShortlistedProgramme(Base):
    __tablename__ = "shortlisted_programmes"

    __table_args__ = (
        UniqueConstraint(
            "profile_id",
            "programme_id",
            name="uq_profile_shortlisted_programme",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    profile_id = Column(
        Integer,
        ForeignKey("student_profiles.id"),
        nullable=False,
        index=True,
    )
    programme_id = Column(
        Integer,
        ForeignKey("programmes.id"),
        nullable=False,
        index=True,
    )

    notes = Column(Text, nullable=True)

    # Optional user-entered additional cost estimate (kept separate from catalogue data).
    custom_cost_label = Column(String(150), nullable=True)
    custom_cost_amount = Column(Numeric(12, 2), nullable=True)
    custom_cost_currency = Column(String(3), nullable=True)
    custom_cost_period = Column(String(30), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    programme = relationship("Programme")
    profile = relationship("StudentProfile")
