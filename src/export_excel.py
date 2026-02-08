"""Export scholarship data to a formatted .xlsx tracker."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

import pandas as pd
from openpyxl import load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.models import Scholarship


def _row(s: Scholarship, today: date) -> dict:
    best_award = s.award_max_usd or s.award_min_usd
    days_left = (
        (s.deadline_date - today).days if s.deadline_date else None
    )
    return {
        "Name": s.name,
        "Provider": s.provider,
        "Award Min ($)": s.award_min_usd,
        "Award Max ($)": s.award_max_usd,
        "Deadline": s.deadline_date.isoformat() if s.deadline_date else "",
        "Days Left": days_left,
        "Cycle Year": s.cycle_year,
        "Geography": s.geography.value,
        "State": s.state or "",
        "Tags": ", ".join(s.tags),
        "Status": s.status.value,
        "Next Action": s.next_action,
        "Essays": len(s.essays),
        "Recs": s.recommendation_letters_count,
        "Merit Only": "Yes" if s.merit_only else "No",
        "Renewable": "",
        "Eligibility": s.eligibility_summary,
        "URL": s.url,
        "Notes": s.notes,
        "Verified": (
            s.last_verified_date.isoformat() if s.last_verified_date else ""
        ),
    }


def export_excel(
    scholarships: list[Scholarship],
    output_path: Path,
    *,
    today: Optional[date] = None,
) -> Path:
    today = today or date.today()
    rows = [_row(s, today) for s in scholarships]
    df = pd.DataFrame(rows)

    # Sort by deadline
    df = df.sort_values(
        by="Deadline", na_position="last"
    ).reset_index(drop=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(output_path, index=False, sheet_name="Scholarships", engine="openpyxl")

    # ── Formatting ─────────────────────────────────────────────────────
    wb = load_workbook(output_path)
    ws = wb["Scholarships"]

    # Header styling
    header_fill = PatternFill(start_color="1B2A4A", end_color="1B2A4A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    for col_idx in range(1, ws.max_column + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
        cell.border = thin_border

    # Column widths
    col_widths = {
        "A": 30,  # Name
        "B": 22,  # Provider
        "C": 12,  # Award Min
        "D": 12,  # Award Max
        "E": 12,  # Deadline
        "F": 10,  # Days Left
        "G": 10,  # Cycle Year
        "H": 10,  # Geography
        "I": 6,   # State
        "J": 22,  # Tags
        "K": 14,  # Status
        "L": 24,  # Next Action
        "M": 7,   # Essays
        "N": 6,   # Recs
        "O": 9,   # Merit Only
        "P": 9,   # Renewable
        "Q": 30,  # Eligibility
        "R": 28,  # URL
        "S": 28,  # Notes
        "T": 12,  # Verified
    }
    for letter, width in col_widths.items():
        ws.column_dimensions[letter].width = width

    # Data cell formatting
    for row_idx in range(2, ws.max_row + 1):
        for col_idx in range(1, ws.max_column + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = thin_border
            cell.alignment = Alignment(
                wrap_text=True, vertical="top"
            )

    # Conditional formatting — Days Left column (F)
    days_col = "F"
    data_range = f"{days_col}2:{days_col}{ws.max_row}"

    # Red if overdue (< 0)
    ws.conditional_formatting.add(
        data_range,
        CellIsRule(
            operator="lessThan",
            formula=["0"],
            fill=PatternFill(bgColor="FEE2E2"),
            font=Font(color="991B1B", bold=True),
        ),
    )
    # Orange if due within 14 days
    ws.conditional_formatting.add(
        data_range,
        CellIsRule(
            operator="between",
            formula=["0", "14"],
            fill=PatternFill(bgColor="FFEDD5"),
            font=Font(color="9A3412", bold=True),
        ),
    )
    # Yellow if due within 30 days
    ws.conditional_formatting.add(
        data_range,
        CellIsRule(
            operator="between",
            formula=["15", "30"],
            fill=PatternFill(bgColor="FEF9C3"),
            font=Font(color="854D0E"),
        ),
    )

    # Status column (K) — color by status
    status_col = "K"
    status_range = f"{status_col}2:{status_col}{ws.max_row}"
    status_colors = {
        "won": ("DCFCE7", "166534"),
        "submitted": ("D1FAE5", "065F46"),
        "drafting": ("FEF9C3", "854D0E"),
        "rejected": ("FEE2E2", "991B1B"),
    }
    for status_val, (bg, fg) in status_colors.items():
        ws.conditional_formatting.add(
            status_range,
            CellIsRule(
                operator="equal",
                formula=[f'"{status_val}"'],
                fill=PatternFill(bgColor=bg),
                font=Font(color=fg),
            ),
        )

    # Auto-filter
    ws.auto_filter.ref = ws.dimensions

    # Freeze top row
    ws.freeze_panes = "A2"

    wb.save(output_path)
    return output_path
