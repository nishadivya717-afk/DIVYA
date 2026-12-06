#!/usr/bin/env python3
"""Fetch real contribution and repository data from GitHub into data/contributions.json."""
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
          "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
    pinnedItems(first: 6, types: REPOSITORY) { nodes { ... on Repository { ...repo } } }
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false,
                 orderBy: {field: PUSHED_AT, direction: DESC}) { nodes { ...repo } }
  }
}
fragment repo on Repository {
  name description url isPrivate
  languages(first: 4, orderBy: {field: SIZE, direction: DESC}) {
    totalSize edges { size node { name } }
  }
}
"""


def simplify(repo):
    total = repo["languages"]["totalSize"] or 1
    return {
        "name": repo["name"],
        "description": repo["description"] or "",
        "url": repo["url"],
        "languages": [{"name": e["node"]["name"], "share": round(e["size"] / total, 4)}
                      for e in repo["languages"]["edges"]],
    }


def select_repos(user, config):
    """Priority: featured_repos in config, then pinned repos, then most recently pushed."""
    login = config["username"].lower()
    public = [r for r in user["repositories"]["nodes"] if not r["isPrivate"]]
    pinned = [r for r in user["pinnedItems"]["nodes"] if r and not r["isPrivate"]]
    wanted = config.get("featured_repos") or []
    if wanted:
        by_name = {r["name"].lower(): r for r in pinned + public}
        missing = [n for n in wanted if n.lower() not in by_name]
        if missing:
            sys.exit(f"featured_repos not found among your public repositories: {missing}")
        chosen = [by_name[n.lower()] for n in wanted]
    else:
        chosen = pinned or [r for r in public if r["name"].lower() != login]
        chosen = chosen[: config.get("max_repos", 4)]
    return [simplify(r) for r in chosen]


def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("Set GH_TOKEN (or GITHUB_TOKEN) first. See SETUP.md.")
    body = json.dumps({"query": QUERY, "variables": {"login": config["username"]}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-cards"})
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.load(response)
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        # Exit before writing, so the last good data is kept.
        sys.exit(f"GitHub API error: {payload.get('errors') or 'user not found'}")
    user = payload["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    out = {
        "schema_version": 1,
        "username": config["username"],
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_contributions": calendar["totalContributions"],
        "days": [{"date": d["date"], "count": d["contributionCount"],
                  "level": LEVELS[d["contributionLevel"]]}
                 for w in calendar["weeks"] for d in w["contributionDays"]],
        "repositories": select_repos(user, config),
    }
    (ROOT / "data" / "contributions.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(out['days'])} days and {len(out['repositories'])} repositories.")


if __name__ == "__main__":
    main()
