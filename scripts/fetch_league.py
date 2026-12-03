"""Write teams.csv and athletes.csv for one league.

Usage (from anywhere):  python scripts/fetch_league.py <sport> <league>
Example:                python scripts/fetch_league.py soccer usa.nwsl
Output:                 <repo>/<sport>/<league>/data/{teams,athletes}.csv + meta.json
"""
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
    if len(sys.argv) != 3:
        sys.exit("Usage: python scripts/fetch_league.py <sport> <league>")
    sport, league = sys.argv[1], sys.argv[2]
    lg_url = espn.league_url(sport, league)
    data_dir = REPO / sport / league / "data"

    teams = espn.load_teams(lg_url)
    write_csv(
        data_dir / "teams.csv",
        ["id", "name", "abbreviation"],
        [[t["id"], t["name"], t["abbreviation"]] for t in sorted(teams.values(), key=lambda t: t["name"])],
    )

    athletes = espn.get_athletes(lg_url, teams)
    write_csv(data_dir / "athletes.csv", ["id", "name", "team_id", "team", "position"], athletes)

    try:
        league_name = espn.fetch(lg_url, espn.PARAMS).get("name", "")
    except requests.RequestException:
        league_name = ""
    meta = {
        "name": league_name,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "teams": len(teams),
        "athletes": len(athletes),
    }
    (data_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()