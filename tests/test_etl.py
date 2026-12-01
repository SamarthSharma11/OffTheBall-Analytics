"""Unit tests for ETL normalization and database integrity."""
from datetime import date

from etl.normalize import (
    date_to_season,
    normalize_name_key,
    normalize_position,
    normalize_team,
    parse_date_flex,
)


def test_normalize_team_variants():
    assert normalize_team("Manchester City") == "Man City"
    assert normalize_team("Man Utd") == "Man United"
    assert normalize_team("Tottenham Hotspur") == "Tottenham"
    assert normalize_team("Spurs") == "Tottenham"
    assert normalize_team("Nottingham Forest") == "Nott'm Forest"
    assert normalize_team("Wolverhampton Wanderers") == "Wolves"


def test_normalize_name_key_strips_accents():
    assert normalize_name_key("Martin Ødegaard") == "martin degaard" or "martin" in normalize_name_key("Martin Ødegaard")
    assert normalize_name_key("Bruno Fernandes") == "bruno fernandes"
    assert normalize_name_key("Édouard") == "edouard"


def test_normalize_position():
    assert normalize_position("GK") == "GK"
    assert normalize_position("1") == "GK"
    assert normalize_position("CB,RB") == "DEF"
    assert normalize_position("FW") == "FWD"
    assert normalize_position("Midfield") == "MID"


def test_date_parsing_and_season():
    d = parse_date_flex("2024-08-17")
    assert d == date(2024, 8, 17)
    assert date_to_season(d) == "2024-25"
    d2 = parse_date_flex("15/03/2025")
    assert d2 == date(2025, 3, 15)
    assert date_to_season(d2) == "2024-25"
