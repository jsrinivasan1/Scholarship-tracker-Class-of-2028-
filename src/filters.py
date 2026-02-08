"""Filter scholarships by deadline window, status, tags, geography, grade, and min award."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from src.models import Geography, Scholarship, Status


def filter_scholarships(
    scholarships: list[Scholarship],
    *,
    deadline_within_days: Optional[int] = None,
    deadline_after: Optional[date] = None,
    deadline_before: Optional[date] = None,
    statuses: Optional[list[Status]] = None,
    tags: Optional[list[str]] = None,
    geography: Optional[Geography] = None,
    state: Optional[str] = None,
    eligible_grade: Optional[int] = None,
    min_award: Optional[int] = None,
    merit_only: Optional[bool] = None,
    needs_verification: Optional[bool] = None,
    today: Optional[date] = None,
) -> list[Scholarship]:
    today = today or date.today()
    result: list[Scholarship] = []

    for s in scholarships:
        # Deadline window (days from today)
        if deadline_within_days is not None and s.deadline_date is not None:
            if s.deadline_date > today + timedelta(days=deadline_within_days):
                continue
            if s.deadline_date < today:
                continue

        # Explicit date range
        if deadline_after is not None and s.deadline_date is not None:
            if s.deadline_date < deadline_after:
                continue
        if deadline_before is not None and s.deadline_date is not None:
            if s.deadline_date > deadline_before:
                continue

        # Skip past deadlines when filtering by window but keep if no deadline
        if deadline_within_days is not None and s.deadline_date is not None:
            if s.deadline_date < today:
                continue

        # Status filter
        if statuses is not None:
            if s.status not in statuses:
                continue

        # Tags (any-match)
        if tags is not None and len(tags) > 0:
            s_tags_lower = {t.lower() for t in s.tags}
            if not any(t.lower() in s_tags_lower for t in tags):
                continue

        # Geography
        if geography is not None:
            if s.geography != geography:
                continue

        # State
        if state is not None:
            if s.state and s.state.upper() != state.upper():
                continue

        # Grade eligibility
        if eligible_grade is not None:
            if eligible_grade not in s.eligible_grades:
                continue

        # Minimum award
        if min_award is not None:
            best = s.award_max_usd or s.award_min_usd
            if best is not None and best < min_award:
                continue

        # Merit only
        if merit_only is not None and merit_only:
            if not s.merit_only:
                continue

        # Needs verification
        if needs_verification is not None:
            if s.needs_verification != needs_verification:
                continue

        result.append(s)

    return result
