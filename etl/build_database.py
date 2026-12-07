"""Idempotent ETL pipeline consolidating local Kaggle archives and online PL data into SQLite/Postgres."""
from __future__ import annotations

import json
import sys
import uuid
from datetime import date
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
from sqlalchemy import delete

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from api.db import (  # noqa: E402
    Match,
    ModelRun,
    Player,
    PlayerCluster,
    PlayerSeasonStat,
    PlayerSimilarity,
    SessionLocal,
    Team,
    Transfer,
    init_db,
)
from etl.normalize import (  # noqa: E402
    CANONICAL_TEAMS,
    date_to_season,
    normalize_name_key,
    normalize_position,
    normalize_team,
    parse_date_flex,
)

RAW_ONLINE = BASE_DIR / "data" / "raw" / "online"
ARCHIVE_2 = BASE_DIR / "archive (2)" / "Premier_League"
ARCHIVE_3 = BASE_DIR / "archive (3)"
PREMLEG_23_24 = BASE_DIR / "Premleg_23_24"
ROOT_MATCHES = BASE_DIR / "premier_league_matches_2021-22_to_2023-24.csv"


def _safe_int(val: Any, default: Optional[int] = 0) -> Optional[int]:
    try:
        if pd.isna(val):
            return default
        return int(round(float(val)))
    except Exception:
        return default


def _safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if pd.isna(val):
            return default
        return float(val)
    except Exception:
        return default


def _ensure_team(db, team_cache: Dict[str, Team], raw_name: Optional[str]) -> Optional[Team]:
    canon = normalize_team(raw_name)
    if not canon:
        return None
    if canon in team_cache:
        return team_cache[canon]
    short, founded = CANONICAL_TEAMS.get(canon, (canon[:3].upper(), None))
    team = Team(id=str(uuid.uuid4()), name=canon, short_name=short, founded_year=founded)
    db.add(team)
    team_cache[canon] = team
    return team


def load_transfermarkt_lookup() -> tuple[dict, dict, dict]:
    """Load Transfermarkt PL players and season market values indexed by normalized name."""
    players_csv = ARCHIVE_3 / "players.csv"
    vals_csv = ARCHIVE_3 / "player_valuations.csv"
    clubs_csv = ARCHIVE_3 / "clubs.csv"

    tm_clubs = pd.read_csv(clubs_csv)
    club_id_to_name = {
        int(r["club_id"]): normalize_team(str(r["name"]))
        for _, r in tm_clubs.iterrows()
        if pd.notna(r["club_id"]) and pd.notna(r["name"])
    }

    tm_players = pd.read_csv(players_csv)
    tm_vals = pd.read_csv(vals_csv)

    # Filter valuations to PL (GB1) or recent seasons >= 2018
    tm_vals["dt"] = pd.to_datetime(tm_vals["date"], errors="coerce")
    tm_vals = tm_vals[tm_vals["dt"].notna() & (tm_vals["dt"] >= "2018-07-01")].copy()
    tm_vals["season"] = tm_vals["dt"].dt.date.map(date_to_season)

    # Keep latest valuation per (player_id, season)
    tm_vals.sort_values("dt", inplace=True)
    latest_vals = tm_vals.groupby(["player_id", "season"], as_index=False).last()

    # Build lookup by player_id -> metadata, and name_key -> list of player_ids
    pid_meta: dict[int, dict] = {}
    name_to_pids: dict[str, list[int]] = {}
    for _, r in tm_players.iterrows():
        pid = int(r["player_id"])
        full_name = str(r["name"]).strip()
        dob = parse_date_flex(str(r["date_of_birth"])) if pd.notna(r["date_of_birth"]) else None
        nat = str(r["country_of_citizenship"]) if pd.notna(r["country_of_citizenship"]) else None
        pos = normalize_position(str(r["position"]) if pd.notna(r["position"]) else None)
        cur_club = club_id_to_name.get(_safe_int(r["current_club_id"], -1))
        last_season = _safe_int(r["last_season"], 0) or 0
        pid_meta[pid] = {
            "player_id": pid,
            "full_name": full_name,
            "dob": dob,
            "nationality": nat,
            "position": pos,
            "club": cur_club,
            "last_season": last_season,
            "market_value_eur": _safe_float(r.get("market_value_in_eur")),
        }
        key = normalize_name_key(full_name)
        name_to_pids.setdefault(key, []).append(pid)

    vals_by_pid: dict[int, list[dict]] = {}
    for _, r in latest_vals.iterrows():
        pid = int(r["player_id"])
        vals_by_pid.setdefault(pid, []).append(
            {
                "season": str(r["season"]),
                "market_value_eur": float(r["market_value_in_eur"]),
                "valuation_date": r["dt"].date(),
                "comp": str(r.get("player_club_domestic_competition_id", "")),
            }
        )

    return pid_meta, name_to_pids, vals_by_pid


def build_matches(db, team_cache: Dict[str, Team]) -> int:
    """Load historical matches from football-data.co.uk + archive(2) possession + live FPL fixtures."""
    # Preload archive(2) touch-based possession ratios keyed by (date_str, home, away)
    possession_map: dict[tuple[str, str, str], tuple[float, float]] = {}
    for fname in ("Premier-league_2021-2022.csv", "Premier-league_2022-2023.csv", "Premier-league_2023-2024.csv"):
        p = ARCHIVE_2 / fname
        if not p.exists():
            continue
        df = pd.read_csv(p)
        for _, r in df.iterrows():
            dt = parse_date_flex(str(r.get("Date")))
            h = normalize_team(str(r.get("Home")))
            a = normalize_team(str(r.get("Away")))
            tx = _safe_float(r.get("Touches_x"))
            ty = _safe_float(r.get("Touches_y"))
            if dt and h and a and tx and ty and (tx + ty) > 0:
                hp = round(100.0 * tx / (tx + ty), 2)
                possession_map[(dt.isoformat(), h, a)] = (hp, round(100.0 - hp, 2))

    seen_keys: set[tuple[str, str, str]] = set()
    rows_added = 0

    def add_match_row(
        season: str,
        dt: Optional[date],
        home_raw: str,
        away_raw: str,
        hg: Optional[int],
        ag: Optional[int],
        hs: Optional[int],
        as_: Optional[int],
        res: Optional[str],
    ) -> None:
        nonlocal rows_added
        if not dt:
            return
        home_team = _ensure_team(db, team_cache, home_raw)
        away_team = _ensure_team(db, team_cache, away_raw)
        if not home_team or not away_team or home_team.id == away_team.id:
            return
        key = (dt.isoformat(), home_team.name, away_team.name)
        if key in seen_keys:
            return
        seen_keys.add(key)

        hp, ap = possession_map.get(key, (None, None))
        if hp is None and hs is not None and as_ is not None and (hs + as_) > 0 and hg is not None:
            # Bounded shot-share possession estimate when touch logs are unavailable
            raw_share = 50.0 + 18.0 * ((hs - as_) / (hs + as_))
            hp = round(max(30.0, min(70.0, raw_share)), 2)
            ap = round(100.0 - hp, 2)

        db.add(
            Match(
                season=season,
                match_date=dt,
                home_team_id=home_team.id,
                away_team_id=away_team.id,
                home_goals=hg,
                away_goals=ag,
                home_shots=hs,
                away_shots=as_,
                home_possession_pct=hp,
                away_possession_pct=ap,
                result=res if res in ("H", "D", "A") else None,
            )
        )
        rows_added += 1

    # 1. User's 2021-22 to 2023-24 CSV
    if ROOT_MATCHES.exists():
        df = pd.read_csv(ROOT_MATCHES)
        for _, r in df.iterrows():
            add_match_row(
                season=str(r["Season"]).strip(),
                dt=parse_date_flex(str(r["Date"])),
                home_raw=str(r["HomeTeam"]),
                away_raw=str(r["AwayTeam"]),
                hg=_safe_int(r.get("FTHG"), None),
                ag=_safe_int(r.get("FTAG"), None),
                hs=_safe_int(r.get("HS"), None),
                as_=_safe_int(r.get("AS"), None),
                res=str(r.get("FTR", "")).strip(),
            )

    # 2. Online football-data.co.uk CSVs (2018-19, 19-20, 20-21, 24-25, 25-26, 26-27)
    for csv_path in sorted((RAW_ONLINE / "matches").glob("E0_*.csv")):
        season = csv_path.stem.replace("E0_", "")
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
        for _, r in df.iterrows():
            if pd.isna(r.get("HomeTeam")) or pd.isna(r.get("AwayTeam")):
                continue
            add_match_row(
                season=season,
                dt=parse_date_flex(str(r.get("Date"))),
                home_raw=str(r["HomeTeam"]),
                away_raw=str(r["AwayTeam"]),
                hg=_safe_int(r.get("FTHG"), None),
                ag=_safe_int(r.get("FTAG"), None),
                hs=_safe_int(r.get("HS"), None),
                as_=_safe_int(r.get("AS"), None),
                res=str(r.get("FTR", "")).strip(),
            )

    # 3. Upcoming unplayed fixtures from live FPL API
    boot_path = RAW_ONLINE / "fpl" / "fpl_bootstrap.json"
    fix_path = RAW_ONLINE / "fpl" / "fpl_fixtures.json"
    if boot_path.exists() and fix_path.exists():
        boot = json.loads(boot_path.read_text(encoding="utf-8"))
        fpl_id_to_team = {t["id"]: t["name"] for t in boot.get("teams", [])}
        fixtures = json.loads(fix_path.read_text(encoding="utf-8"))
        for fx in fixtures:
            if fx.get("finished") or not fx.get("kickoff_time"):
                continue
            dt = parse_date_flex(fx["kickoff_time"])
            if not dt:
                continue
            h_raw = fpl_id_to_team.get(fx.get("team_h"))
            a_raw = fpl_id_to_team.get(fx.get("team_a"))
            if h_raw and a_raw:
                add_match_row(
                    season=date_to_season(dt),
                    dt=dt,
                    home_raw=h_raw,
                    away_raw=a_raw,
                    hg=None,
                    ag=None,
                    hs=None,
                    as_=None,
                    res=None,
                )

    db.flush()
    return rows_added


def aggregate_premleg_23_24() -> Dict[str, dict]:
    """Merge the 2023-24 FotMob/Opta CSVs in Premleg_23_24 into per-player season dicts."""
    if not PREMLEG_23_24.exists():
        return {}

    def read_stat(filename: str) -> pd.DataFrame:
        p = PREMLEG_23_24 / filename
        return pd.read_csv(p) if p.exists() else pd.DataFrame()

    players: Dict[str, dict] = {}

    def ensure_p(name: str, team: str, minutes: int) -> dict:
        key = normalize_name_key(name)
        if key not in players:
            players[key] = {
                "full_name": name.strip(),
                "team": normalize_team(team),
                "minutes_played": minutes,
                "goals": 0,
                "assists": 0,
                "xg": 0.0,
                "xa": 0.0,
                "shots": 0,
                "passes_completed": 0,
                "pass_accuracy_pct": None,
                "dribbles_completed": 0,
                "tackles": 0,
                "interceptions": 0,
            }
        else:
            if minutes > players[key]["minutes_played"]:
                players[key]["minutes_played"] = minutes
        return players[key]

    df_xg = read_stat("player_expected_goals.csv")
    for _, r in df_xg.iterrows():
        rec = ensure_p(str(r["Player"]), str(r["Team"]), _safe_int(r["Minutes"], 0) or 0)
        rec["xg"] = _safe_float(r["Expected Goals (xG)"], 0.0) or 0.0
        rec["goals"] = _safe_int(r["Actual Goals"], 0) or 0

    df_xa = read_stat("player_expected_assists.csv")
    for _, r in df_xa.iterrows():
        rec = ensure_p(str(r["Player"]), str(r["Team"]), _safe_int(r["Minutes"], 0) or 0)
        rec["xa"] = _safe_float(r["Expected Assists (xA)"], 0.0) or 0.0
        rec["assists"] = _safe_int(r["Actual Assists"], 0) or 0

    df_pass = read_stat("player_accurate_passes.csv")
    for _, r in df_pass.iterrows():
        mins = _safe_int(r["Minutes"], 0) or 0
        rec = ensure_p(str(r["Player"]), str(r["Team"]), mins)
        p90 = _safe_float(r["Accurate Passes per 90"], 0.0) or 0.0
        rec["passes_completed"] = int(round(p90 * (mins / 90.0)))
        rec["pass_accuracy_pct"] = _safe_float(r["Pass Success (%)"])

    df_shots = read_stat("player_total_scoring_attempts.csv")
    for _, r in df_shots.iterrows():
        mins = _safe_int(r["Minutes"], 0) or 0
        rec = ensure_p(str(r["Player"]), str(r["Team"]), mins)
        s90 = _safe_float(r["Shots per 90"], 0.0) or 0.0
        rec["shots"] = int(round(s90 * (mins / 90.0)))

    df_drib = read_stat("player_contests_won.csv")
    for _, r in df_drib.iterrows():
        mins = _safe_int(r["Minutes"], 0) or 0
        rec = ensure_p(str(r["Player"]), str(r["Team"]), mins)
        d90 = _safe_float(r["Successful Dribbles per 90"], 0.0) or 0.0
        rec["dribbles_completed"] = int(round(d90 * (mins / 90.0)))

    df_tkl = read_stat("player_tackles_won.csv")
    for _, r in df_tkl.iterrows():
        mins = _safe_int(r["Minutes"], 0) or 0
        rec = ensure_p(str(r["Player"]), str(r["Team"]), mins)
        t90 = _safe_float(r["Tackles per 90"], 0.0) or 0.0
        rec["tackles"] = int(round(t90 * (mins / 90.0)))

    df_int = read_stat("player_interceptions.csv")
    for _, r in df_int.iterrows():
        mins = _safe_int(r["Minutes"], 0) or 0
        rec = ensure_p(str(r["Player"]), str(r["Team"]), mins)
        rec["interceptions"] = _safe_int(r["Total Interceptions"], 0) or 0

    return players


def aggregate_archive2_season(csv_path: Path) -> Dict[str, dict]:
    """Aggregate match-by-match FBref player logs into full-season stats."""
    if not csv_path.exists():
        return {}
    df = pd.read_csv(csv_path)
    # Deduplicate potential duplicate column names like Cmp_x / Att_x
    players: Dict[str, dict] = {}
    for _, r in df.iterrows():
        name = str(r.get("Player", "")).strip()
        if not name or name.lower() == "nan":
            continue
        key = normalize_name_key(name)
        mins = _safe_int(r.get("Min"), 0) or 0
        if mins <= 0:
            continue
        if key not in players:
            age_str = str(r.get("Age", ""))
            age_yr = _safe_int(age_str.split("-")[0], None) if age_str else None
            nat_parts = str(r.get("Nation", "")).split()
            nat = nat_parts[-1] if nat_parts and nat_parts[-1].lower() != "nan" else None
            players[key] = {
                "full_name": name,
                "position": normalize_position(str(r.get("Pos", "MID"))),
                "age": age_yr,
                "nationality": nat,
                "minutes_played": 0,
                "goals": 0,
                "assists": 0,
                "xg": 0.0,
                "xa": 0.0,
                "shots": 0,
                "passes_completed": 0,
                "passes_attempted": 0,
                "dribbles_completed": 0,
                "tackles": 0,
                "interceptions": 0,
            }
        rec = players[key]
        rec["minutes_played"] += mins
        rec["goals"] += _safe_int(r.get("Gls"), 0) or 0
        rec["assists"] += _safe_int(r.get("Ast"), 0) or 0
        rec["xg"] += _safe_float(r.get("xG"), 0.0) or 0.0
        rec["xa"] += _safe_float(r.get("xAG"), 0.0) or 0.0
        rec["shots"] += _safe_int(r.get("Sh"), 0) or 0
        rec["passes_completed"] += _safe_int(r.get("Cmp_x"), 0) or 0
        rec["passes_attempted"] += _safe_int(r.get("Att_x"), 0) or 0
        rec["dribbles_completed"] += _safe_int(r.get("Succ"), 0) or 0
        rec["tackles"] += _safe_int(r.get("Tkl"), 0) or 0
        rec["interceptions"] += _safe_int(r.get("Int"), 0) or 0

    for rec in players.values():
        att = rec.pop("passes_attempted")
        rec["pass_accuracy_pct"] = round(100.0 * rec["passes_completed"] / att, 2) if att > 0 else None
        rec["xg"] = round(rec["xg"], 3)
        rec["xa"] = round(rec["xa"], 3)
    return players


def load_fpl_seasons() -> Dict[str, Dict[str, dict]]:
    """Load vaastav FPL seasons (2021-22..2025-26) plus live 2026-27 bootstrap."""
    seasons_out: Dict[str, Dict[str, dict]] = {}
    fpl_dir = RAW_ONLINE / "fpl"

    for p in sorted(fpl_dir.glob("*_players_raw.csv")):
        season = p.name.split("_players_raw.csv")[0]
        teams_path = fpl_dir / f"{season}_teams.csv"
        tmap = {}
        if teams_path.exists():
            tdf = pd.read_csv(teams_path)
            tmap = {int(r["id"]): normalize_team(str(r["name"])) for _, r in tdf.iterrows()}
        df = pd.read_csv(p)
        seasons_out[season] = _parse_fpl_rows(df.to_dict("records"), tmap)

    boot_path = fpl_dir / "fpl_bootstrap.json"
    if boot_path.exists():
        boot = json.loads(boot_path.read_text(encoding="utf-8"))
        tmap = {int(t["id"]): normalize_team(t["name"]) for t in boot.get("teams", [])}
        seasons_out["2026-27"] = _parse_fpl_rows(boot.get("elements", []), tmap)

    return seasons_out


def _parse_fpl_rows(rows: list[dict], tmap: Dict[int, str]) -> Dict[str, dict]:
    parsed: Dict[str, dict] = {}
    for r in rows:
        mins = _safe_int(r.get("minutes"), 0) or 0
        if mins <= 0:
            continue
        full_name = f"{r.get('first_name', '')} {r.get('second_name', '')}".strip()
        if not full_name:
            full_name = str(r.get("web_name", "")).strip()
        key = normalize_name_key(full_name)
        if not key:
            continue
        pos = normalize_position(str(r.get("element_type", "3")))
        xg = _safe_float(r.get("expected_goals"), None)
        xa = _safe_float(r.get("expected_assists"), None)
        threat = _safe_float(r.get("threat"), 0.0) or 0.0
        creativity = _safe_float(r.get("creativity"), 0.0) or 0.0
        tackles = _safe_int(r.get("tackles"), None)
        cbi = _safe_int(r.get("clearances_blocks_interceptions"), None)
        parsed[key] = {
            "full_name": full_name,
            "position": pos,
            "team": tmap.get(_safe_int(r.get("team"), -1)),
            "dob": parse_date_flex(str(r.get("birth_date"))) if r.get("birth_date") else None,
            "minutes_played": mins,
            "goals": _safe_int(r.get("goals_scored"), 0) or 0,
            "assists": _safe_int(r.get("assists"), 0) or 0,
            "xg": round(xg, 3) if xg is not None else None,
            "xa": round(xa, 3) if xa is not None else None,
            # Reasonable proxies when FPL season lacks raw shot/pass totals
            "shots": max(0, int(round(threat / 18.0))) if threat else None,
            "passes_completed": max(0, int(round(mins * 0.42 + creativity * 0.3))) if mins else None,
            "pass_accuracy_pct": None,
            "dribbles_completed": max(0, int(round(creativity / 30.0))) if creativity else None,
            "tackles": tackles if tackles is not None else None,
            "interceptions": int(round(cbi * 0.35)) if cbi is not None else None,
        }
    return parsed


def run_etl(reset: bool = True) -> dict:
    init_db()
    db = SessionLocal()
    try:
        if reset:
            db.execute(delete(PlayerSimilarity))
            db.execute(delete(PlayerCluster))
            db.execute(delete(ModelRun))
            db.execute(delete(Transfer))
            db.execute(delete(PlayerSeasonStat))
            db.execute(delete(Match))
            db.execute(delete(Player))
            db.execute(delete(Team))
            db.commit()

        team_cache: Dict[str, Team] = {t.name: t for t in db.query(Team).all()}
        for canon, (short, founded) in CANONICAL_TEAMS.items():
            if canon not in team_cache:
                t = Team(id=str(uuid.uuid4()), name=canon, short_name=short, founded_year=founded)
                db.add(t)
                team_cache[canon] = t
        db.flush()

        print("Loading Transfermarkt lookups...")
        pid_meta, name_to_pids, vals_by_pid = load_transfermarkt_lookup()

        print("Building matches table...")
        match_count = build_matches(db, team_cache)
        print(f"  Matches inserted: {match_count}")

        print("Aggregating player stats across 2021-22 .. 2026-27...")
        fpl_seasons = load_fpl_seasons()
        arch2_21 = aggregate_archive2_season(ARCHIVE_2 / "Premier-league_2021-2022_player_data.csv")
        arch2_22 = aggregate_archive2_season(ARCHIVE_2 / "Premier-league_2022-2023_player_data.csv")
        prem_23 = aggregate_premleg_23_24()

        season_sources: Dict[str, Dict[str, dict]] = {}
        for season in sorted(set(list(fpl_seasons.keys()) + ["2021-22", "2022-23", "2023-24"])):
            base_map: Dict[str, dict] = {}
            fpl_map = fpl_seasons.get(season, {})
            rich_map = (
                arch2_21 if season == "2021-22"
                else arch2_22 if season == "2022-23"
                else prem_23 if season == "2023-24"
                else {}
            )
            all_keys = set(fpl_map.keys()) | set(rich_map.keys())
            for k in all_keys:
                f = fpl_map.get(k, {})
                r = rich_map.get(k, {})
                # Prefer rich FBref/FotMob stats where available, enrich with FPL team/dob/pos
                merged = {
                    "full_name": r.get("full_name") or f.get("full_name"),
                    "position": f.get("position") or r.get("position") or "MID",
                    "team": f.get("team") or r.get("team"),
                    "dob": f.get("dob"),
                    "nationality": r.get("nationality"),
                    "minutes_played": r.get("minutes_played") or f.get("minutes_played") or 0,
                    "goals": r.get("goals") if "goals" in r else f.get("goals", 0),
                    "assists": r.get("assists") if "assists" in r else f.get("assists", 0),
                    "xg": r.get("xg") if r.get("xg") is not None else f.get("xg"),
                    "xa": r.get("xa") if r.get("xa") is not None else f.get("xa"),
                    "shots": r.get("shots") if r.get("shots") is not None else f.get("shots"),
                    "passes_completed": r.get("passes_completed") if r.get("passes_completed") is not None else f.get("passes_completed"),
                    "pass_accuracy_pct": r.get("pass_accuracy_pct"),
                    "dribbles_completed": r.get("dribbles_completed") if r.get("dribbles_completed") is not None else f.get("dribbles_completed"),
                    "tackles": r.get("tackles") if r.get("tackles") is not None else f.get("tackles"),
                    "interceptions": r.get("interceptions") if r.get("interceptions") is not None else f.get("interceptions"),
                }
                if merged["minutes_played"] >= 90:
                    base_map[k] = merged
            season_sources[season] = base_map

        # Build master player records ordered chronologically so latest team/pos wins
        player_records: Dict[str, Player] = {}
        player_tm_pid: Dict[str, int] = {}

        def pick_tm_pid(name_key: str, team_name: Optional[str]) -> Optional[int]:
            pids = name_to_pids.get(name_key, [])
            if not pids:
                return None
            if len(pids) == 1:
                return pids[0]
            # Prefer a candidate whose club matches or who has GB1 valuations / highest last_season
            scored = []
            for pid in pids:
                meta = pid_meta[pid]
                vals = vals_by_pid.get(pid, [])
                gb1_bonus = 1000 if any(v["comp"] == "GB1" for v in vals) else 0
                club_bonus = 500 if team_name and meta.get("club") == team_name else 0
                scored.append((gb1_bonus + club_bonus + meta.get("last_season", 0), pid))
            scored.sort(reverse=True)
            return scored[0][1]

        for season in sorted(season_sources.keys()):
            for key, rec in season_sources[season].items():
                team_obj = _ensure_team(db, team_cache, rec.get("team"))
                tm_pid = player_tm_pid.get(key) or pick_tm_pid(key, rec.get("team"))
                if tm_pid:
                    player_tm_pid[key] = tm_pid
                tm_info = pid_meta.get(tm_pid, {}) if tm_pid else {}

                if key not in player_records:
                    p = Player(
                        id=str(uuid.uuid4()),
                        full_name=tm_info.get("full_name") or rec["full_name"],
                        position=rec["position"] or tm_info.get("position") or "MID",
                        current_team_id=team_obj.id if team_obj else None,
                        date_of_birth=tm_info.get("dob") or rec.get("dob"),
                        nationality=tm_info.get("nationality") or rec.get("nationality"),
                        source_ref=f"tm:{tm_pid}" if tm_pid else f"pl:{key}",
                    )
                    db.add(p)
                    player_records[key] = p
                else:
                    p = player_records[key]
                    if team_obj:
                        p.current_team_id = team_obj.id
                    if rec.get("position"):
                        p.position = rec["position"]
                    if not p.date_of_birth and rec.get("dob"):
                        p.date_of_birth = rec["dob"]

                db.add(
                    PlayerSeasonStat(
                        player_id=p.id,
                        season=season,
                        team_id=team_obj.id if team_obj else None,
                        minutes_played=int(rec["minutes_played"]),
                        goals=int(rec["goals"]),
                        assists=int(rec["assists"]),
                        xg=rec["xg"],
                        xa=rec["xa"],
                        shots=rec["shots"],
                        passes_completed=rec["passes_completed"],
                        pass_accuracy_pct=rec["pass_accuracy_pct"],
                        dribbles_completed=rec["dribbles_completed"],
                        tackles=rec["tackles"],
                        interceptions=rec["interceptions"],
                    )
                )

        # Insert Transfermarkt valuations for matched players
        transfer_count = 0
        for key, p in player_records.items():
            tm_pid = player_tm_pid.get(key)
            if not tm_pid:
                continue
            seen_seasons: set[str] = set()
            for v in vals_by_pid.get(tm_pid, []):
                if v["season"] in seen_seasons or v["market_value_eur"] <= 0:
                    continue
                seen_seasons.add(v["season"])
                db.add(
                    Transfer(
                        player_id=p.id,
                        season=v["season"],
                        market_value_eur=v["market_value_eur"],
                        valuation_date=v["valuation_date"],
                    )
                )
                transfer_count += 1

        db.commit()
        stats_count = db.query(PlayerSeasonStat).count()
        summary = {
            "teams": len(team_cache),
            "players": len(player_records),
            "player_season_stats": stats_count,
            "transfers": transfer_count,
            "matches": match_count,
        }
        print("ETL complete:", summary)
        return summary
    finally:
        db.close()


if __name__ == "__main__":
    run_etl(reset=True)
