"""Download missing Premier League match, player, and fixture data from public sources."""
import json
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_ONLINE = BASE_DIR / "data" / "raw" / "online"

HEADERS = {"User-Agent": "OffTheBall-Analytics-ETL/1.0"}

FOOTBALL_DATA_URLS = {
    "E0_2018-19.csv": "https://www.football-data.co.uk/mmz4281/1819/E0.csv",
    "E0_2019-20.csv": "https://www.football-data.co.uk/mmz4281/1920/E0.csv",
    "E0_2020-21.csv": "https://www.football-data.co.uk/mmz4281/2021/E0.csv",
    "E0_2024-25.csv": "https://www.football-data.co.uk/mmz4281/2425/E0.csv",
    "E0_2025-26.csv": "https://www.football-data.co.uk/mmz4281/2526/E0.csv",
    "E0_2026-27.csv": "https://www.football-data.co.uk/mmz4281/2627/E0.csv",
}

VAASTAV_SEASONS = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]

FPL_ENDPOINTS = {
    "fpl_bootstrap.json": "https://fantasy.premierleague.com/api/bootstrap-static/",
    "fpl_fixtures.json": "https://fantasy.premierleague.com/api/fixtures/",
}


def download_file(url: str, dest: Path, force: bool = False) -> bool:
    if dest.exists() and dest.stat().st_size > 0 and not force:
        print(f"  [cached] {dest.name}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, headers=HEADERS, timeout=25)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    print(f"  [fetched] {dest.name} ({len(resp.content):,} bytes)")
    return True


def fetch_all(force: bool = False) -> None:
    print("Fetching football-data.co.uk match CSVs...")
    for filename, url in FOOTBALL_DATA_URLS.items():
        try:
            download_file(url, RAW_ONLINE / "matches" / filename, force=force)
        except Exception as exc:
            print(f"  [warn] {filename}: {exc}")

    print("Fetching vaastav/Fantasy-Premier-League player & team CSVs...")
    for season in VAASTAV_SEASONS:
        base_url = f"https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/{season}"
        for kind in ("players_raw.csv", "teams.csv"):
            dest = RAW_ONLINE / "fpl" / f"{season}_{kind}"
            try:
                download_file(f"{base_url}/{kind}", dest, force=force)
            except Exception as exc:
                print(f"  [warn] {season}_{kind}: {exc}")

    print("Fetching live FPL bootstrap & upcoming fixtures...")
    for filename, url in FPL_ENDPOINTS.items():
        try:
            download_file(url, RAW_ONLINE / "fpl" / filename, force=True)
        except Exception as exc:
            print(f"  [warn] {filename}: {exc}")

    # Quick validation of JSON payloads
    boot = RAW_ONLINE / "fpl" / "fpl_bootstrap.json"
    if boot.exists():
        data = json.loads(boot.read_text(encoding="utf-8"))
        print(f"  Live FPL: {len(data.get('elements', []))} players, {len(data.get('teams', []))} teams")


if __name__ == "__main__":
    fetch_all()
