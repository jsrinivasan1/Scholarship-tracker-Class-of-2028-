"""Generate an .ics calendar with scholarship deadlines and reminders."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Optional
from uuid import uuid5, NAMESPACE_URL

from src.models import Scholarship


def _uid(s: Scholarship) -> str:
    return str(uuid5(NAMESPACE_URL, f"mst-{s.id}"))


def _ics_date(d: date) -> str:
    return d.strftime("%Y%m%d")


def generate_ics(
    scholarships: list[Scholarship],
    output_path: Path,
    *,
    reminders_days: Optional[list[int]] = None,
) -> Path:
    """Write a .ics file for all scholarships that have deadlines.

    reminders_days defaults to [14, 7, 2] — VALARM triggers before the event.
    """
    if reminders_days is None:
        reminders_days = [14, 7, 2]

    lines: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MeritScholarshipTracker//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Scholarship Deadlines",
    ]

    for s in scholarships:
        if s.deadline_date is None:
            continue

        uid = _uid(s)
        summary = f"DEADLINE: {s.name}"
        description = (
            f"Provider: {s.provider}\\n"
            f"Award: ${s.award_min_usd or '?'}"
            f"{'-$' + str(s.award_max_usd) if s.award_max_usd else ''}\\n"
            f"Status: {s.status.value}\\n"
            f"URL: {s.url}"
        ).replace(",", "\\,")

        dt = _ics_date(s.deadline_date)
        # All-day event on the deadline date
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTART;VALUE=DATE:{dt}",
            f"DTEND;VALUE=DATE:{_ics_date(s.deadline_date + timedelta(days=1))}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description}",
            f"DTSTAMP:{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}",
        ])
        if s.url:
            lines.append(f"URL:{s.url}")

        for days_before in reminders_days:
            lines.extend([
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:Scholarship deadline in {days_before} days: {s.name}",
                f"TRIGGER:-P{days_before}D",
                "END:VALARM",
            ])

        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\r\n".join(lines), encoding="utf-8")
    return output_path
