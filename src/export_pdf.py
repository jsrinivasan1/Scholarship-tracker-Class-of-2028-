"""Generate a one-page monthly PDF summary from Jinja2 template.

Uses reportlab as the PDF backend (no system-level dependencies unlike weasyprint).
Falls back to writing an HTML file if reportlab is unavailable.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader

from src.filters import filter_scholarships
from src.models import Scholarship, Status, StudentProfile

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"


def _format_award(s: Scholarship) -> str:
    if s.award_max_usd:
        if s.award_min_usd and s.award_min_usd != s.award_max_usd:
            return f"${s.award_min_usd:,}–${s.award_max_usd:,}"
        return f"${s.award_max_usd:,}"
    if s.award_min_usd:
        return f"${s.award_min_usd:,}"
    return "Varies"


def _build_context(
    scholarships: list[Scholarship],
    profile: StudentProfile,
    today: date,
) -> dict:
    month_label = today.strftime("%B %Y")
    end_30 = today + timedelta(days=30)
    end_60 = today + timedelta(days=60)

    due_30 = filter_scholarships(
        scholarships, deadline_within_days=30, today=today
    )
    upcoming_60 = filter_scholarships(
        scholarships, deadline_within_days=60, today=today
    )
    submitted = [s for s in scholarships if s.status == Status.submitted]
    won = [s for s in scholarships if s.status == Status.won]
    won_value = sum(s.award_max_usd or s.award_min_usd or 0 for s in won)

    # Top targets: due within 60 days, not yet submitted/won/rejected
    active_statuses = [
        Status.not_started, Status.researching,
        Status.drafting, Status.waiting_on_recs,
    ]
    top_targets = [
        s for s in upcoming_60
        if s.status in active_statuses
    ]
    top_targets.sort(key=lambda s: s.deadline_date or date(2099, 12, 31))
    top_targets = top_targets[:12]

    def _days(s: Scholarship) -> Optional[int]:
        if s.deadline_date:
            return (s.deadline_date - today).days
        return None

    top_target_rows = [
        {
            "name": s.name,
            "provider": s.provider,
            "deadline": s.deadline_date.strftime("%b %d") if s.deadline_date else "TBD",
            "days_left": _days(s),
            "award": _format_award(s),
            "status": s.status.value.replace("_", " ").title(),
            "next_action": s.next_action or "—",
        }
        for s in top_targets
    ]

    # Essays due this month
    essays_due = []
    for s in top_targets:
        if s.essays:
            for essay in s.essays:
                essays_due.append({
                    "name": s.name,
                    "prompt": (essay.prompt[:80] + "…") if len(essay.prompt) > 80 else essay.prompt,
                    "word_count": essay.word_count,
                    "deadline": s.deadline_date.strftime("%b %d") if s.deadline_date else "TBD",
                })

    # Pending recs
    pending_recs = [
        {
            "name": s.name,
            "recs_count": s.recommendation_letters_count,
            "deadline": s.deadline_date.strftime("%b %d") if s.deadline_date else "TBD",
        }
        for s in top_targets
        if s.recommendation_letters_count > 0
        and s.status in (Status.not_started, Status.researching, Status.drafting, Status.waiting_on_recs)
    ]

    # All upcoming 60d
    upcoming_rows = [
        {
            "deadline": s.deadline_date.strftime("%b %d, %Y") if s.deadline_date else "TBD",
            "name": s.name,
            "award": _format_award(s),
            "status": s.status.value.replace("_", " ").title(),
        }
        for s in sorted(upcoming_60, key=lambda s: s.deadline_date or date(2099, 12, 31))
    ]

    return {
        "month_label": month_label,
        "profile": profile,
        "generated_date": today.isoformat(),
        "total_count": len(scholarships),
        "due_30": len(due_30),
        "submitted_count": len(submitted),
        "won_count": len(won),
        "won_value": f"{won_value:,}",
        "top_targets": top_target_rows,
        "essays_due": essays_due,
        "pending_recs": pending_recs,
        "upcoming": upcoming_rows,
    }


def render_html(
    scholarships: list[Scholarship],
    profile: StudentProfile,
    *,
    today: Optional[date] = None,
) -> str:
    today = today or date.today()
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=True,
    )
    template = env.get_template("monthly_report.html")
    context = _build_context(scholarships, profile, today)
    return template.render(**context)


def export_pdf(
    scholarships: list[Scholarship],
    profile: StudentProfile,
    output_path: Path,
    *,
    today: Optional[date] = None,
) -> Path:
    """Export monthly summary.

    Tries weasyprint first, then falls back to writing the HTML directly.
    """
    today = today or date.today()
    html_content = render_html(scholarships, profile, today=today)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        from weasyprint import HTML  # type: ignore[import-untyped]
        HTML(string=html_content).write_pdf(str(output_path))
        return output_path
    except ImportError:
        pass

    # Fallback: write HTML (user can print to PDF from browser)
    html_path = output_path.with_suffix(".html")
    html_path.write_text(html_content, encoding="utf-8")
    return html_path
