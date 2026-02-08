"""Pydantic data models for the Merit Scholarship Tracker."""

from __future__ import annotations

import enum
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class Geography(str, enum.Enum):
    national = "national"
    state = "state"
    local = "local"


class Status(str, enum.Enum):
    not_started = "not_started"
    researching = "researching"
    drafting = "drafting"
    waiting_on_recs = "waiting_on_recs"
    submitted = "submitted"
    won = "won"
    rejected = "rejected"


class EssayRequirement(BaseModel):
    prompt: str = ""
    word_count: Optional[int] = None
    required: bool = True


class Scholarship(BaseModel):
    id: str
    name: str
    url: str = ""
    provider: str = ""

    award_min_usd: Optional[int] = None
    award_max_usd: Optional[int] = None

    deadline_date: Optional[date] = None
    deadline_time_local: Optional[str] = None
    cycle_year: int = 2028

    eligible_grades: list[int] = Field(default_factory=lambda: [11, 12])
    eligibility_summary: str = ""
    merit_only: bool = True

    requirements: list[str] = Field(default_factory=list)
    essays: list[EssayRequirement] = Field(default_factory=list)
    recommendation_letters_count: int = 0

    geography: Geography = Geography.national
    state: Optional[str] = None

    tags: list[str] = Field(default_factory=list)

    status: Status = Status.not_started
    next_action: str = ""
    next_action_due_date: Optional[date] = None

    notes: str = ""

    last_verified_date: Optional[date] = None
    verification_source: str = ""

    source_provenance: str = ""
    needs_verification: bool = False
    sample: bool = False


class StudentProfile(BaseModel):
    grad_year: int = 2028
    state: str = "VA"
    region: str = "DMV"
    merit_only: bool = True
    preferred_tags: list[str] = Field(
        default_factory=lambda: ["STEM", "leadership", "service"]
    )
    max_essays_per_month: int = 4
    min_award_usd: int = 500
    time_budget_hours_per_week: int = 5
