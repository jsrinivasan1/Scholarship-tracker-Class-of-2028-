"""Tests for pydantic data models and IO."""

import json
from datetime import date
from pathlib import Path

import pytest

from src.models import (
    EssayRequirement,
    Geography,
    Scholarship,
    Status,
    StudentProfile,
)
from src.io import (
    append_scholarship,
    deduplicate,
    load_profile,
    load_scholarships,
    save_profile,
    save_scholarships,
)


# ── Scholarship model ────────────────────────────────────────────────────

class TestScholarshipModel:
    def test_minimal_valid(self):
        s = Scholarship(id="test-1", name="Test Scholarship")
        assert s.id == "test-1"
        assert s.merit_only is True
        assert s.status == Status.not_started
        assert s.geography == Geography.national
        assert s.eligible_grades == [11, 12]

    def test_full_fields(self):
        s = Scholarship(
            id="full-test",
            name="Full Test Scholarship",
            url="https://example.com",
            provider="Test Foundation",
            award_min_usd=1000,
            award_max_usd=5000,
            deadline_date=date(2028, 1, 15),
            cycle_year=2028,
            eligible_grades=[11, 12],
            eligibility_summary="3.5+ GPA",
            merit_only=True,
            requirements=["transcript", "essay"],
            essays=[
                EssayRequirement(prompt="Describe your goals", word_count=500, required=True),
            ],
            recommendation_letters_count=2,
            geography=Geography.state,
            state="VA",
            tags=["STEM", "leadership"],
            status=Status.drafting,
            next_action="Write essay",
            next_action_due_date=date(2028, 1, 10),
            notes="Priority target",
            last_verified_date=date(2026, 2, 1),
            verification_source="example.com",
        )
        assert s.award_max_usd == 5000
        assert s.geography == Geography.state
        assert len(s.essays) == 1
        assert s.essays[0].word_count == 500

    def test_json_roundtrip(self):
        s = Scholarship(
            id="rt-test",
            name="Roundtrip Test",
            deadline_date=date(2028, 3, 1),
            tags=["STEM"],
        )
        json_str = s.model_dump_json()
        restored = Scholarship.model_validate_json(json_str)
        assert restored.id == s.id
        assert restored.deadline_date == s.deadline_date
        assert restored.tags == s.tags

    def test_status_enum_values(self):
        for val in ["not_started", "researching", "drafting", "waiting_on_recs", "submitted", "won", "rejected"]:
            s = Scholarship(id="enum-test", name="Enum", status=val)
            assert s.status == Status(val)

    def test_geography_enum_values(self):
        for val in ["national", "state", "local"]:
            s = Scholarship(id="geo-test", name="Geo", geography=val)
            assert s.geography == Geography(val)


# ── StudentProfile model ─────────────────────────────────────────────────

class TestStudentProfile:
    def test_defaults(self):
        p = StudentProfile()
        assert p.grad_year == 2028
        assert p.state == "VA"
        assert p.merit_only is True
        assert "STEM" in p.preferred_tags

    def test_custom_values(self):
        p = StudentProfile(
            grad_year=2029,
            state="MD",
            region="DMV",
            preferred_tags=["arts", "service"],
            max_essays_per_month=6,
            min_award_usd=1000,
        )
        assert p.grad_year == 2029
        assert p.state == "MD"
        assert p.max_essays_per_month == 6


# ── JSONL IO ──────────────────────────────────────────────────────────────

class TestJSONLIO:
    def test_save_and_load(self, tmp_path):
        path = tmp_path / "test.jsonl"
        s1 = Scholarship(id="s1", name="One")
        s2 = Scholarship(id="s2", name="Two", deadline_date=date(2028, 6, 1))
        save_scholarships([s1, s2], path)
        loaded = load_scholarships(path)
        assert len(loaded) == 2
        assert loaded[0].id == "s1"
        assert loaded[1].deadline_date == date(2028, 6, 1)

    def test_append(self, tmp_path):
        path = tmp_path / "append.jsonl"
        s1 = Scholarship(id="a1", name="First")
        s2 = Scholarship(id="a2", name="Second")
        append_scholarship(s1, path)
        append_scholarship(s2, path)
        loaded = load_scholarships(path)
        assert len(loaded) == 2

    def test_empty_file(self, tmp_path):
        path = tmp_path / "empty.jsonl"
        path.write_text("")
        loaded = load_scholarships(path)
        assert loaded == []

    def test_nonexistent_file(self, tmp_path):
        path = tmp_path / "nonexistent.jsonl"
        loaded = load_scholarships(path)
        assert loaded == []


# ── Deduplication ─────────────────────────────────────────────────────────

class TestDeduplication:
    def test_removes_duplicates(self):
        s1 = Scholarship(id="d1", name="Test Award", url="https://example.com")
        s2 = Scholarship(id="d2", name="test award", url="https://example.com")
        result = deduplicate([s1, s2])
        assert len(result) == 1

    def test_keeps_unique(self):
        s1 = Scholarship(id="d1", name="Award A", url="https://a.com")
        s2 = Scholarship(id="d2", name="Award B", url="https://b.com")
        result = deduplicate([s1, s2])
        assert len(result) == 2

    def test_same_name_different_url(self):
        s1 = Scholarship(id="d1", name="Same Name", url="https://a.com")
        s2 = Scholarship(id="d2", name="Same Name", url="https://b.com")
        result = deduplicate([s1, s2])
        assert len(result) == 2


# ── YAML profile IO ──────────────────────────────────────────────────────

class TestProfileIO:
    def test_save_and_load(self, tmp_path):
        path = tmp_path / "profile.yaml"
        p = StudentProfile(
            grad_year=2028, state="VA", preferred_tags=["STEM", "arts"]
        )
        save_profile(p, path)
        loaded = load_profile(path)
        assert loaded.grad_year == 2028
        assert "STEM" in loaded.preferred_tags

    def test_default_when_missing(self, tmp_path):
        path = tmp_path / "missing.yaml"
        loaded = load_profile(path)
        assert loaded.grad_year == 2028


# ── Load real data file ──────────────────────────────────────────────────

class TestRealData:
    def test_load_seed_data(self):
        """Ensure the shipped scholarships.jsonl parses without errors."""
        data_path = Path(__file__).resolve().parent.parent / "data" / "scholarships.jsonl"
        if not data_path.exists():
            pytest.skip("scholarships.jsonl not present")
        scholarships = load_scholarships(data_path)
        assert len(scholarships) >= 50  # We seeded 60+
        for s in scholarships:
            assert s.id
            assert s.name

    def test_load_seed_profile(self):
        """Ensure the shipped profile.yaml parses."""
        profile_path = Path(__file__).resolve().parent.parent / "data" / "profile.yaml"
        if not profile_path.exists():
            pytest.skip("profile.yaml not present")
        profile = load_profile(profile_path)
        assert profile.grad_year == 2028
        assert profile.state == "VA"
