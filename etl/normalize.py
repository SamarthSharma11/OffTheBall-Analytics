"""Canonical normalization helpers for Premier League teams, players, positions, and dates."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from typing import Optional, Tuple

# Canonical team name -> (3-letter code, founded_year)
CANONICAL_TEAMS: dict[str, Tuple[str, int]] = {
    "Arsenal": ("ARS", 1886),
    "Aston Villa": ("AVL", 1874),
    "Bournemouth": ("BOU", 1899),
    "Brentford": ("BRE", 1889),
    "Brighton": ("BHA", 1901),
    "Burnley": ("BUR", 1882),
    "Cardiff": ("CAR", 1899),
    "Chelsea": ("CHE", 1905),
    "Crystal Palace": ("CRY", 1905),
    "Everton": ("EVE", 1878),
    "Fulham": ("FUL", 1879),
    "Huddersfield": ("HUD", 1908),
    "Ipswich": ("IPS", 1878),
    "Leeds": ("LEE", 1919),
    "Leicester": ("LEI", 1884),
    "Liverpool": ("LIV", 1892),
    "Luton": ("LUT", 1885),
    "Man City": ("MCI", 1880),
    "Man United": ("MUN", 1878),
    "Newcastle": ("NEW", 1892),
    "Norwich": ("NOR", 1902),
    "Nott'm Forest": ("NFO", 1865),
    "Sheffield United": ("SHU", 1889),
    "Southampton": ("SOU", 1885),
    "Sunderland": ("SUN", 1879),
    "Tottenham": ("TOT", 1882),
    "Watford": ("WAT", 1881),
    "West Brom": ("WBA", 1878),
    "West Ham": ("WHU", 1895),
    "Wolves": ("WOL", 1877),
}

TEAM_ALIASES: dict[str, str] = {
    "afc bournemouth": "Bournemouth",
    "bournemouth": "Bournemouth",
    "arsenal": "Arsenal",
    "arsenal fc": "Arsenal",
    "aston villa": "Aston Villa",
    "brentford": "Brentford",
    "brentford fc": "Brentford",
    "brighton": "Brighton",
    "brighton & hove albion": "Brighton",
    "brighton and hove albion": "Brighton",
    "burnley": "Burnley",
    "burnley fc": "Burnley",
    "cardiff": "Cardiff",
    "cardiff city": "Cardiff",
    "chelsea": "Chelsea",
    "chelsea fc": "Chelsea",
    "crystal palace": "Crystal Palace",
    "everton": "Everton",
    "everton fc": "Everton",
    "fulham": "Fulham",
    "fulham fc": "Fulham",
    "huddersfield": "Huddersfield",
    "huddersfield town": "Huddersfield",
    "ipswich": "Ipswich",
    "ipswich town": "Ipswich",
    "leeds": "Leeds",
    "leeds united": "Leeds",
    "leicester": "Leicester",
    "leicester city": "Leicester",
    "liverpool": "Liverpool",
    "liverpool fc": "Liverpool",
    "luton": "Luton",
    "luton town": "Luton",
    "man city": "Man City",
    "manchester city": "Man City",
    "man utd": "Man United",
    "man united": "Man United",
    "manchester utd": "Man United",
    "manchester united": "Man United",
    "newcastle": "Newcastle",
    "newcastle utd": "Newcastle",
    "newcastle united": "Newcastle",
    "norwich": "Norwich",
    "norwich city": "Norwich",
    "nott'm forest": "Nott'm Forest",
    "nottingham forest": "Nott'm Forest",
    "sheffield utd": "Sheffield United",
    "sheffield united": "Sheffield United",
    "southampton": "Southampton",
    "southampton fc": "Southampton",
    "sunderland": "Sunderland",
    "sunderland afc": "Sunderland",
    "spurs": "Tottenham",
    "tottenham": "Tottenham",
    "tottenham hotspur": "Tottenham",
    "watford": "Watford",
    "watford fc": "Watford",
    "west brom": "West Brom",
    "west bromwich albion": "West Brom",
    "west ham": "West Ham",
    "west ham united": "West Ham",
    "wolves": "Wolves",
    "wolverhampton wanderers": "Wolves",
}


def normalize_team(raw: Optional[str]) -> Optional[str]:
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    key = cleaned.lower()
    if key in TEAM_ALIASES:
        return TEAM_ALIASES[key]
    for canonical in CANONICAL_TEAMS:
        if canonical.lower() == key:
            return canonical
    return cleaned


def normalize_name_key(name: Optional[str]) -> str:
    if not name or not isinstance(name, str):
        return ""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_position(raw: Optional[str]) -> str:
    if not raw:
        return "MID"
    val = str(raw).strip().upper()
    tokens = set(re.split(r"[^A-Z0-9]+", val))
    if val in {"GK", "GOALKEEPER", "1"} or "GK" in tokens or "GOALKEEPER" in tokens:
        return "GK"
    if val in {"2", "DEF", "DEFENDER", "DF"} or tokens & {"CB", "LB", "RB", "WB", "LWB", "RWB", "DF", "DEF", "DEFENDER", "2"}:
        return "DEF"
    if val in {"4", "FWD", "FW", "ATTACK"} or tokens & {"FW", "FWD", "ST", "CF", "LW", "RW", "ATTACK", "4"}:
        return "FWD"
    return "MID"


def parse_date_flex(raw: Optional[str]) -> Optional[date]:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or s.lower() == "nan":
        return None
    s = s.split("T")[0].split(" ")[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def date_to_season(dt: date) -> str:
    """Map a football date to 'YYYY-YY' season string (Aug-Jul cycle)."""
    start_year = dt.year if dt.month >= 7 else dt.year - 1
    end_short = str(start_year + 1)[-2:]
    return f"{start_year}-{end_short}"
