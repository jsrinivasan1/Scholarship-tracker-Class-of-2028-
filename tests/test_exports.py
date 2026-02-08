"""Tests for Excel, PDF/HTML, and ICS calendar exports."""

from datetime import date
from pathlib import Path

import pytest

from src.calendar_ics import generate_ics
from src.export_excel import export_excel
from src.export_pdf import render_html
from src.models import EssayRequirement, Geography, Scholarship, Status, StudentProfile


# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture
def profile():
    return StudentProfile(
        grad_year=2028,
        state="VA",
        preferred_tags=["STEM", "leadership"],
    )


@pytest.fixture
def sample_scholarships():
    return [
        Scholarship(
            id="test-1",
            name="Virginia STEM Award",
            provider="VA STEM Foundation",
            award_min_usd=2000,
            award_max_usd=5000,
            deadline_date=date(2028, 1, 15),
            geography=Geography.state,
            state="VA",
            tags=["STEM"],
            status=Status.drafting,
            next_action="Write essay",
            eligibility_summary="3.5+ GPA; VA resident; STEM major.",
            essays=[
                EssayRequirement(prompt="Why STEM?", word_count=500, required=True),
            ],
            recommendation_letters_count=1,
        ),
        Scholarship(
            id="test-2",
            name="National Leadership Scholarship",
            provider="Leadership Foundation",
            award_min_usd=10000,
            award_max_usd=10000,
            deadline_date=date(2028, 2, 28),
            geography=Geography.national,
            tags=["leadership"],
            status=Status.not_started,
            eligibility_summary="Strong leadership record.",
        ),
        Scholarship(
            id="test-3",
            name="Past Deadline Award",
            provider="Old Foundation",
            award_max_usd=1000,
            deadline_date=date(2027, 6, 1),
            geography=Geography.national,
            tags=["service"],
            status=Status.submitted,
        ),
        Scholarship(
            id="test-4",
            name="No Deadline Award",
            provider="Flexible Foundation",
            award_max_usd=3000,
            geography=Geography.local,
            state="VA",
            tags=["arts"],
            status=Status.researching,
        ),
    ]


# ── ICS Calendar ──────────────────────────────────────────────────────────

class TestICSCalendar:
    def test_generates_ics_file(self, tmp_path, sample_scholarships):
        output = tmp_path / "test.ics"
        result = generate_ics(sample_scholarships, output)
        assert result.exists()
        content = result.read_text(encoding="utf-8")
        assert "BEGIN:VCALENDAR" in content
        assert "END:VCALENDAR" in content

    def test_contains_events(self, tmp_path, sample_scholarships):
        output = tmp_path / "test.ics"
        generate_ics(sample_scholarships, output)
        content = output.read_text(encoding="utf-8")
        # Should have events for scholarships with deadlines (3 of 4)
        assert content.count("BEGIN:VEVENT") == 3

    def test_contains_reminders(self, tmp_path, sample_scholarships):
        output = tmp_path / "test.ics"
        generate_ics(sample_scholarships, output, reminders_days=[14, 7, 2])
        content = output.read_text(encoding="utf-8")
        assert "BEGIN:VALARM" in content
        assert "TRIGGER:-P14D" in content
        assert "TRIGGER:-P7D" in content
        assert "TRIGGER:-P2D" in content

    def test_skips_no_deadline(self, tmp_path):
        s = Scholarship(id="no-dl", name="No Deadline")
        output = tmp_path / "test.ics"
        generate_ics([s], output)
        content = output.read_text(encoding="utf-8")
        assert "BEGIN:VEVENT" not in content

    def test_event_summary_contains_name(self, tmp_path, sample_scholarships):
        output = tmp_path / "test.ics"
        generate_ics(sample_scholarships, output)
        content = output.read_text(encoding="utf-8")
        assert "Virginia STEM Award" in content

    def test_custom_reminders(self, tmp_path, sample_scholarships):
        output = tmp_path / "test.ics"
        generate_ics(sample_scholarships, output, reminders_days=[30])
        content = output.read_text(encoding="utf-8")
        assert "TRIGGER:-P30D" in content
        assert "TRIGGER:-P14D" not in content


# ── Excel Export ──────────────────────────────────────────────────────────

class TestExcelExport:
    def test_creates_xlsx(self, tmp_path, sample_scholarships):
        output = tmp_path / "test.xlsx"
        result = export_excel(sample_scholarships, output, today=date(2027, 12, 1))
        assert result.exists()
        assert result.suffix == ".xlsx"

    def test_xlsx_has_data(self, tmp_path, sample_scholarships):
        import openpyxl

        output = tmp_path / "test.xlsx"
        export_excel(sample_scholarships, output, today=date(2027, 12, 1))
        wb = openpyxl.load_workbook(output)
        ws = wb["Scholarships"]
        # Header + 4 data rows
        assert ws.max_row == 5
        # Check header
        assert ws.cell(1, 1).value == "Name"

    def test_xlsx_days_left_calculation(self, tmp_path, sample_scholarships):
        import openpyxl

        output = tmp_path / "test.xlsx"
        today = date(2027, 12, 1)
        export_excel(sample_scholarships, output, today=today)
        wb = openpyxl.load_workbook(output)
        ws = wb["Scholarships"]

        # Find a row with the STEM award (deadline 2028-01-15)
        for row in range(2, ws.max_row + 1):
            if ws.cell(row, 1).value == "Virginia STEM Award":
                days_left = ws.cell(row, 6).value  # Column F = Days Left
                assert days_left == 45  # Jan 15 - Dec 1 = 45
                break

    def test_xlsx_has_auto_filter(self, tmp_path, sample_scholarships):
        import openpyxl

        output = tmp_path / "test.xlsx"
        export_excel(sample_scholarships, output)
        wb = openpyxl.load_workbook(output)
        ws = wb["Scholarships"]
        assert ws.auto_filter.ref is not None

    def test_xlsx_frozen_panes(self, tmp_path, sample_scholarships):
        import openpyxl

        output = tmp_path / "test.xlsx"
        export_excel(sample_scholarships, output)
        wb = openpyxl.load_workbook(output)
        ws = wb["Scholarships"]
        assert ws.freeze_panes == "A2"


# ── PDF / HTML Export ─────────────────────────────────────────────────────

class TestHTMLExport:
    def test_renders_html(self, sample_scholarships, profile):
        html = render_html(sample_scholarships, profile, today=date(2027, 12, 1))
        assert "<!DOCTYPE html>" in html
        assert "Monthly Summary" in html

    def test_html_contains_scholarship_names(self, sample_scholarships, profile):
        # Use a date where both test-1 (Jan 15) and test-2 (Feb 28) are within 60 days
        html = render_html(sample_scholarships, profile, today=date(2028, 1, 1))
        assert "Virginia STEM Award" in html
        assert "National Leadership Scholarship" in html

    def test_html_contains_stats(self, sample_scholarships, profile):
        html = render_html(sample_scholarships, profile, today=date(2027, 12, 1))
        assert "Total Tracked" in html
        assert "Submitted" in html

    def test_html_with_no_scholarships(self, profile):
        html = render_html([], profile, today=date(2027, 12, 1))
        assert "<!DOCTYPE html>" in html
        assert "No upcoming targets" in html

    def test_html_essays_section(self, sample_scholarships, profile):
        html = render_html(sample_scholarships, profile, today=date(2027, 12, 1))
        assert "Essays Due" in html

    def test_html_class_of_2028(self, sample_scholarships, profile):
        html = render_html(sample_scholarships, profile, today=date(2027, 12, 1))
        assert "2028" in html
