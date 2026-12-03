"""Write teams.csv and athletes.csv for one league.

Usage (from anywhere):  python scripts/fetch_league.py <sport> <league> [--season YEAR]
Example:                python scripts/fetch_league.py soccer usa.nwsl 
Output:                 <repo>/<sport>/<league>/data/{teams,athletes}.csv + meta.json
Example w/ year:        python scripts/fetch_league.py basketball wnba --season 2026
Output:                 <repo>/<sport>/<league>/data/{teams,athletes}.csv + meta.json

Some leagues use the flat path, others use the season + year e.g. /wnba/seasons/2026/teams
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

import espn

REPO = Path(__file__).resolve().parent.parent


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"Saved {len(rows)} rows to {path.relative_to(REPO)}")


def main():
    ap = argparse.ArgumentParser(description="Fetch teams and athletes for one league.")
    ap.add_argument("sport", help="ESPN sport slug, e.g. soccer")
    ap.add_argument("league", help="ESPN league slug, e.g. usa.nwsl")
    ap.add_argument("--season", help="season year, e.g. 2026 (uses /seasons/<year>/ paths)")
    args = ap.parse_args()
 
    lg_url = espn.league_url(args.sport, args.league)
    scope = espn.season_url(lg_url, args.season)
    data_dir = REPO / args.sport / args.league / "data"
 
    teams = espn.load_teams(scope)
    write_csv(
        data_dir / "teams.csv",
        ["id", "name", "abbreviation"],
        [[t["id"], t["name"], t["abbreviation"]] for t in sorted(teams.values(), key=lambda t: t["name"])],
    )
 
    athletes = espn.get_athletes(scope, teams)
    write_csv(data_dir / "athletes.csv", ["id", "name", "team_id", "team", "position"], athletes)
 
    try:
        league_name = espn.fetch(lg_url, espn.PARAMS).get("name", "")
    except requests.RequestException:
        league_name = ""
    meta = {
        "name": league_name,
        "season": args.season or "",
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "teams": len(teams),
        "athletes": len(athletes),
    }
    (data_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
 
 
if __name__ == "__main__":
    main()