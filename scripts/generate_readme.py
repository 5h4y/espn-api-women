"""Generate league READMEs and refresh the league index in the top-level README.

Usage:  python scripts/generate_readme.py                  (every league with data)
        python scripts/generate_readme.py <sport> <league>  (rebuild one league README)

Either way, the index between the <!-- leagues:start --> and <!-- leagues:end -->
markers in the top-level README.md is refreshed. Everything outside the markers
is left exactly as written.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import espn

REPO = Path(__file__).resolve().parent.parent
START, END = "<!-- leagues:start -->", "<!-- leagues:end -->"


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_meta(data_dir):
    path = data_dir / "meta.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def esc(text):
    """Keep pipes in names from breaking Markdown tables."""
    return (text or "").replace("|", "\\|")


def build(sport, league):
    data_dir = REPO / sport / league / "data"
    teams = read_csv(data_dir / "teams.csv")
    athletes = read_csv(data_dir / "athletes.csv")
    meta = load_meta(data_dir)

    lg = espn.league_url(sport, league)
    season = meta.get("season")
    scope = espn.season_url(lg, season)
    scoreboard = f"https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard"
    title = meta.get("name") or league
    counts = Counter(a["team_id"] for a in athletes)
    example = next((a for a in athletes if a["id"]), None)

    out = [
        f"# {title} (`{league}`)",
        "",
        "",
        f"**Last updated:** {meta.get('updated', 'unknown')}  ",
        f"**Teams:** {len(teams)} | **Athletes:** {len(athletes)}" + (f" | **Season:** {season}" if season else ""),
        "",
        "Data files: [`teams.csv`](data/teams.csv), [`athletes.csv`](data/athletes.csv)",
        "",
        "## Endpoints",
        "",
        "| Resource | URL |",
        "| --- | --- |",
        f"| League info | `{lg}` |",
        f"| Teams | `{lg}/teams` |",
        f"| Athletes (paginated `$ref` list) | `{lg}/athletes?limit=500&page=1` |",
    ]
    if example:
        out.append(f"| Single athlete (e.g. {esc(example['name'])}) | `{lg}/athletes/{example['id']}` |")
    out.append(f"| Scoreboard (site API) | `{scoreboard}` |")

    out += [
        "",
        "",
        "## Teams",
        "",
        "| Team | Abbr | ID | Athletes |",
        "| --- | --- | --- | --- |",
    ]
    for t in teams:
        out.append(f"| [{esc(t['name'])}]({lg}/teams/{t['id']}) | {esc(t['abbreviation'])} | {t['id']} | {counts.get(t['id'], 0)} |")
    if counts.get(""):
        out.append(f"| *No team listed* | | | {counts['']} |")

    out.append("")
    path = REPO / sport / league / "README.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {path.relative_to(REPO)}")


def update_index():
    """Rewrite only the block between the markers in the top-level README."""
    readme = REPO / "README.md"
    if not readme.exists():
        print("No top-level README.md; skipping index.")
        return
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"Top-level README is missing the {START} / {END} markers; skipping index.")
        return

    leagues = []
    for p in sorted(REPO.glob("*/*/data/athletes.csv")):
        sport, league = p.parents[2].name, p.parents[1].name
        leagues.append((sport, league, load_meta(p.parent)))

    dates = [m["updated"] for _, _, m in leagues if m.get("updated")]
    block = []
    if dates:
        block += [f"**Last updated:** {max(dates)}", ""]
    block += ["| Sport | League | Teams | Athletes | Updated |", "| --- | --- | --- | --- | --- |"]
    last_sport = None
    for sport, league, meta in leagues:
        label = esc(meta.get("name") or league)
        sport_cell = sport.replace("-", " ").title() if sport != last_sport else ""
        last_sport = sport
        block.append(
            f"| {sport_cell} | [{label}]({sport}/{league}/README.md) "
            f"| {meta.get('teams', '—')} | {meta.get('athletes', '—')} | {meta.get('updated', '—')} |"
        )

    head = text[: text.index(START) + len(START)]
    tail = text[text.index(END):]
    readme.write_text(head + "\n" + "\n".join(block) + "\n" + tail, encoding="utf-8")
    print("Updated league index in README.md")


def main():
    if len(sys.argv) == 3:
        build(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 1:
        found = sorted(REPO.glob("*/*/data/athletes.csv"))
        if not found:
            sys.exit("No league data found. Run scripts/fetch_league.py first.")
        for p in found:
            build(p.parents[2].name, p.parents[1].name)
    else:
        sys.exit("Usage: python scripts/generate_readme.py [<sport> <league>]")
    update_index()


if __name__ == "__main__":
    main()