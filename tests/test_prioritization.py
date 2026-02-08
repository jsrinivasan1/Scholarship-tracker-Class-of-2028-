"""Tests for filtering and prioritization logic."""

from datetime import date

import pytest

from src.filters import filter_scholarships
from src.models import Geography, Scholarship, Status, StudentProfile
from src.prioritize import ScoreBreakdown, prioritize, score_scholarship


# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture
def profile():
    return StudentProfile(
        grad_year=2028,
        state="VA",
        region="DMV",
        preferred_tags=["STEM", "leadership", "service"],
        min_award_usd=500,
    )


@pytest.fixture
def today():
    return date(2027, 10, 1)


def _sch(**kwargs) -> Scholarship:
    defaults = dict(id="test", name="Test", merit_only=True)
    defaults.update(kwargs)
    return Scholarship(**defaults)


# ── Filter tests ──────────────────────────────────────────────────────────

class TestFilters:
    def test_deadline_within_days(self, today):
        s1 = _sch(id="s1", deadline_date=date(2027, 10, 15))  # 14d away
        s2 = _sch(id="s2", deadline_date=date(2028, 3, 1))    # ~150d away
        s3 = _sch(id="s3", deadline_date=date(2027, 9, 20))   # past
        result = filter_scholarships([s1, s2, s3], deadline_within_days=30, today=today)
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_status_filter(self):
        s1 = _sch(id="s1", status=Status.drafting)
        s2 = _sch(id="s2", status=Status.submitted)
        result = filter_scholarships([s1, s2], statuses=[Status.drafting])
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_tags_filter(self):
        s1 = _sch(id="s1", tags=["STEM", "leadership"])
        s2 = _sch(id="s2", tags=["arts"])
        result = filter_scholarships([s1, s2], tags=["STEM"])
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_tags_case_insensitive(self):
        s1 = _sch(id="s1", tags=["stem"])
        result = filter_scholarships([s1], tags=["STEM"])
        assert len(result) == 1

    def test_geography_filter(self):
        s1 = _sch(id="s1", geography=Geography.state, state="VA")
        s2 = _sch(id="s2", geography=Geography.national)
        result = filter_scholarships([s1, s2], geography=Geography.state)
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_grade_filter(self):
        s1 = _sch(id="s1", eligible_grades=[11, 12])
        s2 = _sch(id="s2", eligible_grades=[12])
        result = filter_scholarships([s1, s2], eligible_grade=11)
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_min_award_filter(self):
        s1 = _sch(id="s1", award_max_usd=10000)
        s2 = _sch(id="s2", award_max_usd=200)
        result = filter_scholarships([s1, s2], min_award=500)
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_merit_only_filter(self):
        s1 = _sch(id="s1", merit_only=True)
        s2 = _sch(id="s2", merit_only=False)
        result = filter_scholarships([s1, s2], merit_only=True)
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_no_filters_returns_all(self):
        s1 = _sch(id="s1")
        s2 = _sch(id="s2")
        result = filter_scholarships([s1, s2])
        assert len(result) == 2

    def test_combined_filters(self, today):
        s1 = _sch(
            id="s1",
            deadline_date=date(2027, 10, 15),
            tags=["STEM"],
            geography=Geography.state,
            merit_only=True,
        )
        s2 = _sch(
            id="s2",
            deadline_date=date(2027, 10, 20),
            tags=["arts"],
            geography=Geography.national,
            merit_only=True,
        )
        result = filter_scholarships(
            [s1, s2],
            deadline_within_days=30,
            tags=["STEM"],
            geography=Geography.state,
            today=today,
        )
        assert len(result) == 1
        assert result[0].id == "s1"

    def test_needs_verification(self):
        s1 = _sch(id="s1", needs_verification=True)
        s2 = _sch(id="s2", needs_verification=False)
        result = filter_scholarships([s1, s2], needs_verification=True)
        assert len(result) == 1
        assert result[0].id == "s1"


# ── Scoring tests ─────────────────────────────────────────────────────────

class TestScoring:
    def test_urgency_very_close(self, profile, today):
        s = _sch(deadline_date=date(2027, 10, 8))  # 7 days out
        score = score_scholarship(s, profile, today=today)
        assert score.urgency == 30

    def test_urgency_30_days(self, profile, today):
        s = _sch(deadline_date=date(2027, 10, 25))  # 24 days out
        score = score_scholarship(s, profile, today=today)
        assert score.urgency == 25

    def test_urgency_past_deadline(self, profile, today):
        s = _sch(deadline_date=date(2027, 9, 15))
        score = score_scholarship(s, profile, today=today)
        assert score.urgency == 0

    def test_urgency_no_deadline(self, profile, today):
        s = _sch(deadline_date=None)
        score = score_scholarship(s, profile, today=today)
        assert score.urgency == 5

    def test_fit_va_bonus(self, profile, today):
        s = _sch(state="VA", geography=Geography.state)
        score = score_scholarship(s, profile, today=today)
        assert score.fit >= 8  # VA bonus at minimum

    def test_fit_tag_match(self, profile, today):
        s = _sch(tags=["STEM", "leadership"])
        score = score_scholarship(s, profile, today=today)
        assert any("Tag match" in r for r in score.reasons)

    def test_payout_high(self, profile, today):
        s = _sch(award_max_usd=100000)
        score = score_scholarship(s, profile, today=today)
        assert score.payout >= 22

    def test_payout_low(self, profile, today):
        s = _sch(award_max_usd=500)
        score = score_scholarship(s, profile, today=today)
        assert score.payout <= 6

    def test_payout_zero(self, profile, today):
        s = _sch(award_min_usd=None, award_max_usd=None)
        score = score_scholarship(s, profile, today=today)
        assert score.payout == 2  # unknown gets some credit

    def test_effort_penalty_essays(self, profile, today):
        from src.models import EssayRequirement
        s = _sch(
            essays=[
                EssayRequirement(prompt="Essay 1", word_count=500, required=True),
                EssayRequirement(prompt="Essay 2", word_count=500, required=True),
            ],
            recommendation_letters_count=2,
        )
        score = score_scholarship(s, profile, today=today)
        # 2 essays * 2 + 2 recs * 1.5 = 7
        assert score.effort_penalty == 7

    def test_confidence_penalty_missing_fields(self, profile, today):
        s = _sch(
            deadline_date=None,
            award_min_usd=None,
            award_max_usd=None,
            eligible_grades=[],
            needs_verification=True,
        )
        score = score_scholarship(s, profile, today=today)
        assert score.confidence_penalty > 0

    def test_total_is_sum(self, profile, today):
        s = _sch(
            deadline_date=date(2027, 10, 15),
            award_max_usd=5000,
            tags=["STEM"],
            state="VA",
            geography=Geography.state,
        )
        score = score_scholarship(s, profile, today=today)
        expected = round(
            score.urgency + score.fit + score.payout
            - score.effort_penalty - score.confidence_penalty,
            1,
        )
        assert score.total == expected

    def test_reasons_populated(self, profile, today):
        s = _sch(
            deadline_date=date(2027, 10, 15),
            tags=["STEM"],
            award_max_usd=5000,
        )
        score = score_scholarship(s, profile, today=today)
        assert len(score.reasons) >= 3


# ── Prioritize ranking tests ─────────────────────────────────────────────

class TestPrioritizeRanking:
    def test_higher_score_ranked_first(self, profile, today):
        s_high = _sch(
            id="high",
            deadline_date=date(2027, 10, 8),
            award_max_usd=50000,
            tags=["STEM"],
            state="VA",
            geography=Geography.state,
        )
        s_low = _sch(
            id="low",
            deadline_date=date(2028, 6, 1),
            award_max_usd=500,
            tags=["arts"],
        )
        ranked = prioritize([s_high, s_low], profile, today=today)
        assert ranked[0][0].id == "high"
        assert ranked[0][1].total > ranked[1][1].total

    def test_top_n_limits(self, profile, today):
        scholarships = [
            _sch(id=f"s{i}", deadline_date=date(2027, 10, 15 + i))
            for i in range(10)
        ]
        ranked = prioritize(scholarships, profile, top_n=3, today=today)
        assert len(ranked) == 3

    def test_deterministic_sort(self, profile, today):
        """Same input produces same output (stable sort)."""
        scholarships = [
            _sch(id="a", deadline_date=date(2027, 10, 15), award_max_usd=5000),
            _sch(id="b", deadline_date=date(2027, 10, 15), award_max_usd=5000),
        ]
        r1 = prioritize(scholarships, profile, today=today)
        r2 = prioritize(scholarships, profile, today=today)
        assert [x[0].id for x in r1] == [x[0].id for x in r2]

    def test_empty_input(self, profile, today):
        ranked = prioritize([], profile, today=today)
        assert ranked == []
