"""Transparent merit-scholarship prioritization scoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from src.models import Scholarship, StudentProfile


@dataclass
class ScoreBreakdown:
    urgency: float = 0.0
    fit: float = 0.0
    payout: float = 0.0
    effort_penalty: float = 0.0
    confidence_penalty: float = 0.0
    total: float = 0.0
    reasons: list[str] = field(default_factory=list)


def score_scholarship(
    s: Scholarship,
    profile: StudentProfile,
    *,
    today: Optional[date] = None,
) -> ScoreBreakdown:
    today = today or date.today()
    b = ScoreBreakdown()

    # ── Urgency (0–30 pts): closer deadline = higher score ────────────
    if s.deadline_date is not None:
        days_left = (s.deadline_date - today).days
        if days_left < 0:
            b.urgency = 0
            b.reasons.append("Deadline passed")
        elif days_left <= 14:
            b.urgency = 30
            b.reasons.append(f"Due in {days_left}d — very urgent")
        elif days_left <= 30:
            b.urgency = 25
            b.reasons.append(f"Due in {days_left}d — urgent")
        elif days_left <= 60:
            b.urgency = 20
            b.reasons.append(f"Due in {days_left}d — approaching")
        elif days_left <= 90:
            b.urgency = 15
            b.reasons.append(f"Due in {days_left}d — upcoming")
        elif days_left <= 180:
            b.urgency = 10
            b.reasons.append(f"Due in {days_left}d — moderate lead time")
        else:
            b.urgency = 5
            b.reasons.append(f"Due in {days_left}d — far out")
    else:
        b.urgency = 5
        b.reasons.append("No deadline set — low urgency")

    # ── Fit (0–30 pts): geography + grade + preferred tags ────────────
    fit = 0

    # Geography: VA/DMV boost
    if s.state and s.state.upper() == profile.state.upper():
        fit += 8
        b.reasons.append("Virginia-specific (+8)")
    elif s.geography.value == "local":
        fit += 6
        b.reasons.append("Local scholarship (+6)")
    elif s.geography.value == "state":
        fit += 5
        b.reasons.append("State-level (+5)")
    elif s.geography.value == "national":
        fit += 3
        b.reasons.append("National (+3)")

    # Grade eligibility (assume current grade from profile)
    # For a 2028 grad, in spring 2027 they're in 11th grade
    current_year = today.year
    current_month = today.month
    # Academic year: if month >= 8, grade = 12 - (grad_year - current_year - 1)
    if current_month >= 8:
        current_grade = 12 - (profile.grad_year - current_year - 1)
    else:
        current_grade = 12 - (profile.grad_year - current_year)
    current_grade = max(9, min(12, current_grade))

    if current_grade in s.eligible_grades:
        fit += 6
        b.reasons.append(f"Grade {current_grade} eligible (+6)")
    else:
        fit += 0
        b.reasons.append(f"Grade {current_grade} not in eligible grades {s.eligible_grades}")

    # Preferred tags match
    if profile.preferred_tags and s.tags:
        s_tags_lower = {t.lower() for t in s.tags}
        matches = [t for t in profile.preferred_tags if t.lower() in s_tags_lower]
        tag_pts = min(len(matches) * 4, 16)
        fit += tag_pts
        if matches:
            b.reasons.append(f"Tag match: {', '.join(matches)} (+{tag_pts})")

    b.fit = min(fit, 30)

    # ── Payout (0–25 pts): higher award = higher score ────────────────
    best_award = s.award_max_usd or s.award_min_usd or 0
    if best_award >= 50000:
        b.payout = 25
    elif best_award >= 20000:
        b.payout = 22
    elif best_award >= 10000:
        b.payout = 18
    elif best_award >= 5000:
        b.payout = 14
    elif best_award >= 2500:
        b.payout = 10
    elif best_award >= 1000:
        b.payout = 6
    elif best_award > 0:
        b.payout = 3
    else:
        b.payout = 2  # unknown award still gets some credit
    b.reasons.append(f"Award ${best_award:,} → {b.payout} pts")

    # ── Effort penalty (0–10 pts deducted) ────────────────────────────
    essay_count = len(s.essays)
    recs = s.recommendation_letters_count
    effort = essay_count * 2 + recs * 1.5
    b.effort_penalty = min(effort, 10)
    if b.effort_penalty > 0:
        parts = []
        if essay_count:
            parts.append(f"{essay_count} essay(s)")
        if recs:
            parts.append(f"{recs} rec(s)")
        b.reasons.append(f"Effort: {', '.join(parts)} (-{b.effort_penalty:.0f})")

    # ── Confidence penalty (0–10 pts deducted) ────────────────────────
    missing: list[str] = []
    if s.deadline_date is None:
        missing.append("deadline")
    if s.award_min_usd is None and s.award_max_usd is None:
        missing.append("award amount")
    if not s.eligible_grades:
        missing.append("eligible grades")
    if s.needs_verification:
        missing.append("needs verification")

    b.confidence_penalty = min(len(missing) * 3, 10)
    if missing:
        b.reasons.append(
            f"Missing: {', '.join(missing)} (-{b.confidence_penalty})"
        )

    # ── Total ─────────────────────────────────────────────────────────
    b.total = round(
        b.urgency + b.fit + b.payout - b.effort_penalty - b.confidence_penalty,
        1,
    )
    return b


def prioritize(
    scholarships: list[Scholarship],
    profile: StudentProfile,
    *,
    top_n: Optional[int] = None,
    today: Optional[date] = None,
) -> list[tuple[Scholarship, ScoreBreakdown]]:
    today = today or date.today()
    scored = [
        (s, score_scholarship(s, profile, today=today))
        for s in scholarships
    ]
    # Sort by total descending, then by deadline ascending for ties
    scored.sort(
        key=lambda x: (
            -x[1].total,
            x[0].deadline_date or date(2099, 12, 31),
        )
    )
    if top_n is not None:
        scored = scored[:top_n]
    return scored
