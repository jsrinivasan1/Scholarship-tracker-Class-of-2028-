# Merit Scholarship Tracker — Class of 2028 (Virginia/DMV)

A Python CLI tool for discovering, tracking, and managing merit scholarship
applications. Built for a Virginia 10th-grader (Class of 2028, college Fall 2028).

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# View your scholarships
python -m src.cli list

# See top priorities for the next 90 days
python -m src.cli prioritize --days 90 --top 15

# Export everything (Excel + PDF + calendar)
python -m src.cli export
```

## Setup

**Requirements:** Python 3.11+

```bash
# Clone or download this repo
cd Scholarships

# Install dependencies
pip install -r requirements.txt

# (Optional) Edit your student profile
# Edit data/profile.yaml with your GPA, state, preferred tags, etc.
```

## CLI Commands

All commands run via `python -m src.cli <command>`.

### `add` — Add a scholarship interactively
```bash
python -m src.cli add
# Prompts for name, provider, URL, award, deadline, geography, tags, etc.
```

### `import-text` — Parse pasted text into a scholarship entry
```bash
# Paste text from a scholarship website
python -m src.cli import-text
# Or pipe text directly
echo "Cameron Impact Scholarship $200,000 Deadline: September 14, 2027" | python -m src.cli import-text
```

### `list` — Browse scholarships with filters
```bash
# All scholarships due within 60 days
python -m src.cli list --days 60

# Only STEM scholarships
python -m src.cli list --tags STEM

# Virginia state scholarships
python -m src.cli list --geo state

# Filter by status
python -m src.cli list --status drafting

# Scholarships needing verification
python -m src.cli list --needs-verification
```

### `prioritize` — Ranked list with scoring explanations
```bash
# Top 10 for next 90 days
python -m src.cli prioritize --top 10 --days 90

# Top 20 for next 30 days (crunch time)
python -m src.cli prioritize --top 20 --days 30
```

Output includes a transparent score breakdown:
- **Urgency** (0–30 pts): closer deadline = higher
- **Fit** (0–30 pts): Virginia bonus, grade eligibility, tag matches
- **Payout** (0–25 pts): higher award = higher
- **Effort penalty** (0–10 pts deducted): more essays/recs = lower
- **Confidence penalty** (0–10 pts deducted): missing fields = lower

### `calendar` — Generate .ics file with deadlines
```bash
python -m src.cli calendar
# Creates output/deadlines.ics with 14d/7d/2d reminders
```

Import into Google Calendar, Apple Calendar, or Outlook.

### `export` — Generate all export files
```bash
python -m src.cli export
# Creates:
#   output/tracker.xlsx     — formatted Excel with filters & conditional formatting
#   output/monthly_summary.html (or .pdf if weasyprint installed)
#   output/deadlines.ics    — calendar file
#   output/changes.md       — summary log
```

### `verify-due` — Check for stale data
```bash
# Scholarships not verified in 30+ days
python -m src.cli verify-due --days 30
```

## Files

```
├── data/
│   ├── scholarships.jsonl   # Primary scholarship database (append-friendly)
│   ├── profile.yaml         # Student profile for eligibility matching
│   └── sources.md           # Curated list of where to look for scholarships
├── src/
│   ├── models.py            # Pydantic schemas (Scholarship, StudentProfile)
│   ├── io.py                # JSONL/YAML read/write helpers
│   ├── filters.py           # Multi-criteria filtering
│   ├── prioritize.py        # Transparent scoring engine
│   ├── calendar_ics.py      # .ics calendar generation
│   ├── export_excel.py      # Formatted .xlsx export
│   ├── export_pdf.py        # Monthly PDF/HTML summary
│   └── cli.py               # Typer CLI entry point
├── templates/
│   └── monthly_report.html  # Jinja2 template for PDF summary
├── tests/
│   ├── test_schema.py       # Data model validation tests
│   ├── test_prioritization.py
│   └── test_exports.py
├── timeline_2026_2028.md    # Class of 2028 planning guide
├── index.html               # Standalone HTML tracker (bonus)
└── README.md
```

## Data Model

Each scholarship entry (in `scholarships.jsonl`) includes:
- `id`, `name`, `url`, `provider`
- `award_min_usd`, `award_max_usd`
- `deadline_date`, `cycle_year`
- `eligible_grades`, `eligibility_summary`
- `merit_only` (bool)
- `requirements`, `essays`, `recommendation_letters_count`
- `geography` (national/state/local), `state`
- `tags` (STEM, leadership, service, arts, entrepreneurship, etc.)
- `status` (not_started → researching → drafting → waiting_on_recs → submitted → won/rejected)
- `next_action`, `next_action_due_date`
- `notes`
- `last_verified_date`, `verification_source`

## Sample Data

The tracker ships with **60+ pre-seeded scholarships** marked `"sample": true`:
- ~40% National merit programs
- ~45% Virginia/DMV state and local
- ~15% STEM, arts, service, entrepreneurship
- All merit-focused (need-based excluded unless merit-primary)

## Expanding the Dataset

See `data/sources.md` for a curated list of 100+ places to find scholarships.
Workflow:

1. Visit a source page from `sources.md`
2. Copy the scholarship description text
3. Run `python -m src.cli import-text` and paste
4. Confirm/edit the parsed fields
5. Entry is added with `needs_verification=True`

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```
