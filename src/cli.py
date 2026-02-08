"""Typer CLI for the Merit Scholarship Tracker."""

from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import typer

from src.calendar_ics import generate_ics
from src.export_excel import export_excel
from src.export_pdf import export_pdf
from src.filters import filter_scholarships
from src.io import (
    SCHOLARSHIPS_PATH,
    append_scholarship,
    deduplicate,
    load_profile,
    load_scholarships,
    save_scholarships,
)
from src.models import (
    EssayRequirement,
    Geography,
    Scholarship,
    Status,
)
from src.prioritize import prioritize

app = typer.Typer(
    name="mst",
    help="Merit Scholarship Tracker — Class of 2028 (Virginia/DMV)",
    add_completion=False,
)

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"


# ── helpers ────────────────────────────────────────────────────────────────

def _make_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:60]


def _print_table(rows: list[dict], columns: list[str]) -> None:
    """Simple console table printer."""
    widths = {c: len(c) for c in columns}
    for row in rows:
        for c in columns:
            widths[c] = max(widths[c], len(str(row.get(c, ""))))

    header = " | ".join(c.ljust(widths[c]) for c in columns)
    sep = "-+-".join("-" * widths[c] for c in columns)
    typer.echo(header)
    typer.echo(sep)
    for row in rows:
        line = " | ".join(str(row.get(c, "")).ljust(widths[c]) for c in columns)
        typer.echo(line)


# ── ADD ────────────────────────────────────────────────────────────────────

@app.command()
def add(
    name: str = typer.Option(..., prompt="Scholarship name"),
    provider: str = typer.Option("", prompt="Provider/sponsor"),
    url: str = typer.Option("", prompt="URL"),
    award_min: Optional[int] = typer.Option(None, prompt="Min award ($, or empty)"),
    award_max: Optional[int] = typer.Option(None, prompt="Max award ($, or empty)"),
    deadline: Optional[str] = typer.Option(None, prompt="Deadline (YYYY-MM-DD, or empty)"),
    geography: str = typer.Option("national", prompt="Geography (national/state/local)"),
    state: Optional[str] = typer.Option(None, prompt="State (e.g. VA, or empty)"),
    tags: str = typer.Option("", prompt="Tags (comma-separated: STEM, leadership, etc.)"),
    eligibility: str = typer.Option("", prompt="Eligibility summary"),
    merit_only: bool = typer.Option(True, prompt="Merit only?"),
) -> None:
    """Interactively add a new scholarship."""
    sid = _make_id(name)
    deadline_date = date.fromisoformat(deadline) if deadline else None
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]

    sch = Scholarship(
        id=sid,
        name=name,
        provider=provider,
        url=url,
        award_min_usd=award_min,
        award_max_usd=award_max,
        deadline_date=deadline_date,
        geography=Geography(geography),
        state=state,
        tags=tag_list,
        eligibility_summary=eligibility,
        merit_only=merit_only,
        last_verified_date=date.today(),
        verification_source="manual entry",
    )

    append_scholarship(sch)
    typer.echo(f"[OK] Added '{name}' (id={sid})")


# ── IMPORT-TEXT ────────────────────────────────────────────────────────────

@app.command("import-text")
def import_text(
    text: Optional[str] = typer.Option(None, "--text", "-t", help="Pasted text (or reads from stdin)"),
) -> None:
    """Parse pasted scholarship page text and create an entry. Asks for confirmation on uncertain fields."""
    if text is None:
        typer.echo("Paste the scholarship text below (end with Ctrl-D / Ctrl-Z):")
        text = sys.stdin.read()

    if not text.strip():
        typer.echo("No text provided.")
        raise typer.Exit(1)

    # Heuristic extraction
    name_guess = _extract_first_line(text)
    deadline_guess = _extract_date(text)
    amount_guess = _extract_amount(text)
    url_guess = _extract_url(text)

    typer.echo("\n── Parsed Fields (confirm or edit) ──")
    name = typer.prompt("Name", default=name_guess)
    provider = typer.prompt("Provider", default="")
    deadline_str = typer.prompt("Deadline (YYYY-MM-DD)", default=deadline_guess or "")
    amount_str = typer.prompt("Max award ($)", default=str(amount_guess) if amount_guess else "")
    url_val = typer.prompt("URL", default=url_guess or "")
    geography = typer.prompt("Geography (national/state/local)", default="national")
    state_val = typer.prompt("State (e.g. VA)", default="")
    tags_str = typer.prompt("Tags (comma-separated)", default="")
    eligibility = typer.prompt("Eligibility summary", default="")

    deadline_date = None
    if deadline_str:
        try:
            deadline_date = date.fromisoformat(deadline_str)
        except ValueError:
            typer.echo(f"Warning: could not parse date '{deadline_str}', leaving blank")

    award_max = None
    if amount_str:
        try:
            award_max = int(amount_str.replace(",", "").replace("$", ""))
        except ValueError:
            pass

    sid = _make_id(name)
    tag_list = [t.strip() for t in tags_str.split(",") if t.strip()]

    sch = Scholarship(
        id=sid,
        name=name,
        provider=provider,
        url=url_val,
        award_max_usd=award_max,
        deadline_date=deadline_date,
        geography=Geography(geography) if geography in ("national", "state", "local") else Geography.national,
        state=state_val or None,
        tags=tag_list,
        eligibility_summary=eligibility,
        merit_only=True,
        needs_verification=True,
        last_verified_date=date.today(),
        verification_source="import-text",
    )

    append_scholarship(sch)
    typer.echo(f"[OK] Added '{name}' (id={sid}, needs_verification=True)")


def _extract_first_line(text: str) -> str:
    for line in text.strip().splitlines():
        line = line.strip()
        if len(line) > 5:
            return line[:120]
    return ""


def _extract_date(text: str) -> Optional[str]:
    # Look for YYYY-MM-DD
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if m:
        return m.group(1)
    # Look for Month DD, YYYY
    m = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)"
        r"\s+(\d{1,2}),?\s+(\d{4})",
        text,
        re.IGNORECASE,
    )
    if m:
        from datetime import datetime
        try:
            dt = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%B %d %Y")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def _extract_amount(text: str) -> Optional[int]:
    m = re.search(r"\$\s?([\d,]+)", text)
    if m:
        try:
            return int(m.group(1).replace(",", ""))
        except ValueError:
            pass
    return None


def _extract_url(text: str) -> Optional[str]:
    m = re.search(r"(https?://\S+)", text)
    if m:
        return m.group(1).rstrip(".,;)")
    return None


# ── LIST ───────────────────────────────────────────────────────────────────

@app.command("list")
def list_scholarships(
    days: Optional[int] = typer.Option(None, "--days", "-d", help="Deadline within N days"),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Comma-separated tags"),
    geography: Optional[str] = typer.Option(None, "--geo", help="national/state/local"),
    grade: Optional[int] = typer.Option(None, "--grade", help="Eligible grade"),
    min_award: Optional[int] = typer.Option(None, "--min-award", help="Minimum award ($)"),
    merit: bool = typer.Option(True, "--merit/--all", help="Merit-only filter"),
    verification: Optional[bool] = typer.Option(None, "--needs-verification", help="Filter by verification status"),
) -> None:
    """List scholarships with filters."""
    scholarships = load_scholarships()
    if not scholarships:
        typer.echo("No scholarships in database. Use 'add' or 'import-text' first.")
        raise typer.Exit()

    tag_list = [t.strip() for t in tags.split(",")] if tags else None
    status_list = [Status(status)] if status else None
    geo = Geography(geography) if geography else None

    filtered = filter_scholarships(
        scholarships,
        deadline_within_days=days,
        statuses=status_list,
        tags=tag_list,
        geography=geo,
        eligible_grade=grade,
        min_award=min_award,
        merit_only=merit if merit else None,
        needs_verification=verification,
    )

    filtered.sort(key=lambda s: (s.deadline_date or date(2099, 12, 31)))

    if not filtered:
        typer.echo("No scholarships match the given filters.")
        raise typer.Exit()

    rows = []
    for s in filtered:
        days_left = ""
        if s.deadline_date:
            d = (s.deadline_date - date.today()).days
            days_left = f"{d}d"
        rows.append({
            "Name": s.name[:35],
            "Deadline": s.deadline_date.isoformat() if s.deadline_date else "TBD",
            "Days": days_left,
            "Award": f"${s.award_max_usd or s.award_min_usd or 0:,}",
            "Status": s.status.value,
            "Tags": ", ".join(s.tags[:3]),
        })

    typer.echo(f"\n{len(filtered)} scholarship(s) found:\n")
    _print_table(rows, ["Name", "Deadline", "Days", "Award", "Status", "Tags"])


# ── PRIORITIZE ─────────────────────────────────────────────────────────────

@app.command("prioritize")
def prioritize_cmd(
    top_n: int = typer.Option(15, "--top", "-n", help="Number of results"),
    days: int = typer.Option(90, "--days", "-d", help="Deadline window (30/60/90)"),
) -> None:
    """Show top-N prioritized scholarships with scoring explanations."""
    scholarships = load_scholarships()
    profile = load_profile()

    filtered = filter_scholarships(
        scholarships, deadline_within_days=days, merit_only=True
    )

    ranked = prioritize(filtered, profile, top_n=top_n)

    if not ranked:
        typer.echo("No scholarships found in the given window.")
        raise typer.Exit()

    typer.echo(f"\n>> Top {len(ranked)} scholarships (next {days} days):\n")
    for i, (s, score) in enumerate(ranked, 1):
        days_left = ""
        if s.deadline_date:
            d = (s.deadline_date - date.today()).days
            days_left = f"({d}d left)"

        typer.echo(
            f"  {i:2d}. [{score.total:5.1f} pts] {s.name}\n"
            f"      Award: ${s.award_max_usd or s.award_min_usd or 0:,} | "
            f"Deadline: {s.deadline_date or 'TBD'} {days_left} | "
            f"Status: {s.status.value}\n"
            f"      Scoring: urgency={score.urgency:.0f} fit={score.fit:.0f} "
            f"payout={score.payout:.0f} effort=-{score.effort_penalty:.0f} "
            f"confidence=-{score.confidence_penalty:.0f}\n"
            f"      Why: {'; '.join(score.reasons[:4])}\n"
        )


# ── CALENDAR ───────────────────────────────────────────────────────────────

@app.command()
def calendar(
    output: Path = typer.Option(
        OUTPUT_DIR / "deadlines.ics", "--output", "-o"
    ),
) -> None:
    """Generate deadlines.ics with reminders (14d/7d/2d)."""
    scholarships = load_scholarships()
    future = [s for s in scholarships if s.deadline_date and s.deadline_date >= date.today()]

    if not future:
        typer.echo("No future deadlines to export.")
        raise typer.Exit()

    path = generate_ics(future, output)
    typer.echo(f"[OK] Calendar exported: {path}  ({len(future)} events)")


# ── EXPORT ─────────────────────────────────────────────────────────────────

@app.command()
def export(
    output_dir: Path = typer.Option(OUTPUT_DIR, "--output-dir", "-o"),
    excel: bool = typer.Option(True, "--excel/--no-excel"),
    pdf: bool = typer.Option(True, "--pdf/--no-pdf"),
    ics: bool = typer.Option(True, "--ics/--no-ics"),
) -> None:
    """Export tracker.xlsx, monthly_summary.pdf, and deadlines.ics."""
    scholarships = load_scholarships()
    profile = load_profile()
    output_dir.mkdir(parents=True, exist_ok=True)

    if not scholarships:
        typer.echo("No scholarships to export.")
        raise typer.Exit()

    if excel:
        path = export_excel(scholarships, output_dir / "tracker.xlsx")
        typer.echo(f"[OK] Excel: {path}")

    if pdf:
        path = export_pdf(scholarships, profile, output_dir / "monthly_summary.pdf")
        typer.echo(f"[OK] PDF/HTML: {path}")

    if ics:
        future = [s for s in scholarships if s.deadline_date and s.deadline_date >= date.today()]
        if future:
            path = generate_ics(future, output_dir / "deadlines.ics")
            typer.echo(f"[OK] Calendar: {path}  ({len(future)} events)")

    # changes.md
    changes_path = output_dir / "changes.md"
    _write_changes(scholarships, changes_path)
    typer.echo(f"[OK] Changes log: {changes_path}")


def _write_changes(scholarships: list[Scholarship], path: Path) -> None:
    lines = [
        f"# Scholarship Tracker — Export {date.today().isoformat()}\n",
        f"Total entries: {len(scholarships)}\n",
    ]
    by_status: dict[str, int] = {}
    for s in scholarships:
        by_status[s.status.value] = by_status.get(s.status.value, 0) + 1
    lines.append("## Status Summary\n")
    for st, count in sorted(by_status.items()):
        lines.append(f"- {st}: {count}")

    needs_verify = [s for s in scholarships if s.needs_verification]
    if needs_verify:
        lines.append(f"\n## Needs Verification ({len(needs_verify)})\n")
        for s in needs_verify:
            lines.append(f"- {s.name} ({s.url or 'no URL'})")

    path.write_text("\n".join(lines), encoding="utf-8")


# ── VERIFY-DUE ─────────────────────────────────────────────────────────────

@app.command("verify-due")
def verify_due(
    older_than_days: int = typer.Option(30, "--days", "-d", help="Not verified in N days"),
) -> None:
    """List scholarships not verified recently so user can re-check."""
    scholarships = load_scholarships()
    cutoff = date.today() - timedelta(days=older_than_days)

    stale = [
        s for s in scholarships
        if s.last_verified_date is None or s.last_verified_date < cutoff
    ]

    if not stale:
        typer.echo(f"All scholarships verified within the last {older_than_days} days. [OK]")
        raise typer.Exit()

    typer.echo(f"\n{len(stale)} scholarship(s) not verified in {older_than_days}+ days:\n")
    rows = []
    for s in stale:
        rows.append({
            "Name": s.name[:35],
            "Last Verified": s.last_verified_date.isoformat() if s.last_verified_date else "Never",
            "Source": s.verification_source or "—",
            "URL": s.url[:40] if s.url else "—",
        })

    _print_table(rows, ["Name", "Last Verified", "Source", "URL"])


if __name__ == "__main__":
    app()
