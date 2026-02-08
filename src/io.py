"""Read/write helpers for JSONL scholarship data and YAML profile."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import yaml

from src.models import Scholarship, StudentProfile

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SCHOLARSHIPS_PATH = DATA_DIR / "scholarships.jsonl"
PROFILE_PATH = DATA_DIR / "profile.yaml"


# ── JSONL helpers ──────────────────────────────────────────────────────────

def load_scholarships(path: Optional[Path] = None) -> list[Scholarship]:
    path = path or SCHOLARSHIPS_PATH
    if not path.exists():
        return []
    scholarships: list[Scholarship] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            scholarships.append(Scholarship.model_validate_json(line))
    return scholarships


def save_scholarships(
    scholarships: list[Scholarship], path: Optional[Path] = None
) -> None:
    path = path or SCHOLARSHIPS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for s in scholarships:
            f.write(s.model_dump_json() + "\n")


def append_scholarship(
    scholarship: Scholarship, path: Optional[Path] = None
) -> None:
    path = path or SCHOLARSHIPS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(scholarship.model_dump_json() + "\n")


def deduplicate(scholarships: list[Scholarship]) -> list[Scholarship]:
    """Remove duplicates by normalised name + url."""
    seen: set[str] = set()
    result: list[Scholarship] = []
    for s in scholarships:
        key = (s.name.strip().lower(), s.url.strip().lower())
        fingerprint = f"{key[0]}||{key[1]}"
        if fingerprint not in seen:
            seen.add(fingerprint)
            result.append(s)
    return result


# ── YAML profile ───────────────────────────────────────────────────────────

def load_profile(path: Optional[Path] = None) -> StudentProfile:
    path = path or PROFILE_PATH
    if not path.exists():
        return StudentProfile()
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return StudentProfile.model_validate(data)


def save_profile(
    profile: StudentProfile, path: Optional[Path] = None
) -> None:
    path = path or PROFILE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(
            json.loads(profile.model_dump_json()),
            f,
            default_flow_style=False,
            sort_keys=False,
        )
