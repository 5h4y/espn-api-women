"""Shared helpers for ESPN's unofficial core API (sports.core.api.espn.com).

Collection endpoints return paginated lists of $ref links; these helpers
handle paging, retries, caching of shared resources, and flattening
athlete/team records into simple rows.
"""
import re
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = "https://sports.core.api.espn.com/v2/sports"
PARAMS = {"lang": "en", "region": "us"}

session = requests.Session()
_retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
session.mount("https://", HTTPAdapter(max_retries=_retry, pool_maxsize=16))


def league_url(sport, league):
    """e.g. league_url('soccer', 'usa.nwsl') -> .../sports/soccer/leagues/usa.nwsl"""
    return f"{BASE}/{sport}/leagues/{league}"

def season_url(lg_url, season=None):
    """Scope a league URL to one season. Without a season, ESPN's flat league
    path returns whatever it returns (possibly historical franchises), so
    pass a season whenever you can."""
    return f"{lg_url}/seasons/{season}" if season else lg_url

def fetch(url, params=None):
    r = session.get(url.replace("http://", "https://"), params=params, timeout=15)
    r.raise_for_status()
    return r.json()


@lru_cache(maxsize=None)
def fetch_cached(url):
    """For shared resources (teams, positions) that many athletes point to."""
    return fetch(url)


def get_refs(url, page_size=500):
    """Page through a collection endpoint and return every $ref URL."""
    refs, page = [], 1
    while True:
        data = fetch(url, {**PARAMS, "limit": page_size, "page": page})
        refs += [item["$ref"] for item in data["items"]]
        if page >= data.get("pageCount", 1):
            return refs
        page += 1


def ref_id(ref, kind):
    """Pull the numeric ID after /<kind>/ in a $ref URL (e.g. 'athletes')."""
    m = re.search(rf"/{kind}/(\d+)", ref)
    return m.group(1) if m else ""


def load_teams(lg_url):
    """Return {team_id: {'id', 'name', 'abbreviation'}} for a league."""
    teams = {}
    try:
        refs = get_refs(f"{lg_url}/teams")
    except requests.RequestException as e:
        print(f"Could not load teams collection: {e}")
        return teams
    for ref in refs:
        try:
            data = fetch(ref)
        except requests.RequestException as e:
            print(f"Failed team {ref}: {e}")
            continue
        tid = ref_id(ref, "teams")
        teams[tid] = {
            "id": tid,
            "name": data.get("displayName", ""),
            "abbreviation": data.get("abbreviation", ""),
        }
    return teams


def get_athlete(ref, teams):
    """Fetch one athlete record and return [id, name, team_id, team, position]."""
    athlete_id = ref_id(ref, "athletes")
    try:
        data = fetch(ref)

        team_id, team = "", ""
        team_ref = (data.get("team") or {}).get("$ref")
        if team_ref:
            team_id = ref_id(team_ref, "teams")
            known = teams.get(team_id)
            team = known["name"] if known else fetch_cached(team_ref).get("displayName", "")

        pos = data.get("position") or {}
        position = pos.get("displayName") or pos.get("name")
        if not position and pos.get("$ref"):
            position = fetch_cached(pos["$ref"]).get("displayName", "")

        name = data.get("displayName") or data.get("fullName")
        return [athlete_id, name, team_id, team, position or ""]
    except requests.RequestException as e:
        print(f"Failed athlete {athlete_id}: {e}")
        return [athlete_id, "", "", "", ""]


def get_athletes(lg_url, teams, workers=8):
    """Return athlete rows for a league, sorted by team then name (no team last)."""
    refs = get_refs(f"{lg_url}/athletes")
    print(f"Found {len(refs)} athletes, fetching details...")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda r: get_athlete(r, teams), refs))
    rows.sort(key=lambda r: (r[3] or "~", r[1] or ""))
    return rows