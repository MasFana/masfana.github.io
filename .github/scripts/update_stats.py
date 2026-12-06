#!/usr/bin/env python3
"""Update GitHub repo, star, and follower counts in index.html and sitemap.xml."""

import argparse
import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = ROOT / "index.html"
SITEMAP_PATH = ROOT / "sitemap.xml"
USER = "MasFana"


def fetch_json(url: str, token: str | None) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "masfana-stats-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_repos(token: str | None) -> list[dict]:
    repos: list[dict] = []
    page = 1
    while True:
        url = f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}"
        batch = fetch_json(url, token)
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def update_html_stats(
    html: str,
    own_repos: int,
    public_repos: int,
    stars_total: int,
    followers: int,
    repo_stars: dict[str, int],
) -> str:
    figures = {
        "own_repos": str(own_repos),
        "public_repos": str(public_repos),
        "stars_total": str(stars_total),
        "followers": str(followers),
    }

    html = re.sub(
        r'(data-figure="(own_repos|public_repos|stars_total|followers)"[^>]*>)\d+(<)',
        lambda m: f"{m.group(1)}{figures[m.group(2)]}{m.group(3)}",
        html,
    )

    def replace_stars(m: re.Match[str]) -> str:
        repo_key = m.group(2).lower()
        if repo_key not in repo_stars:
            return m.group(0)
        prefix = m.group(3) or ""
        return f"{m.group(1)}{prefix}{repo_stars[repo_key]}{m.group(4)}"

    html = re.sub(
        r'(data-stars="([^"]+)"[^>]*>)(★\s*)?\d+(<)',
        replace_stars,
        html,
    )

    html = re.sub(
        r"(have started\s+)\d+(\s+repositories of my own)",
        rf"\g<1>{own_repos}\g<2>",
        html,
    )
    html = re.sub(
        r"\b\d+(?=\s+public repositories in all\b)",
        str(public_repos),
        html,
    )
    html = re.sub(
        r"\b\d+\s+own repositories\s+(out(?:\s+of)?)\s+\d+\s+public,\s+\d+\s+stars:",
        lambda m: f"{own_repos} own repositories {m.group(1)} {public_repos} public, {stars_total} stars:",
        html,
    )
    html = re.sub(
        r'("interactionType":"https://schema\.org/FollowAction","userInteractionCount":)\d+',
        rf"\g<1>{followers}",
        html,
    )
    return html


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force-date", action="store_true")
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN") or None
    user = fetch_json(f"https://api.github.com/users/{USER}", token)
    repos = fetch_repos(token)

    public_repos = int(user["public_repos"])
    followers = int(user["followers"])
    own_repos_list = [r for r in repos if not r.get("fork")]
    own_repos = len(own_repos_list)
    stars_total = sum(int(r["stargazers_count"]) for r in own_repos_list)
    repo_stars = {r["name"].lower(): int(r["stargazers_count"]) for r in repos}

    original_html = INDEX_PATH.read_text(encoding="utf-8")
    updated_html = update_html_stats(
        original_html,
        own_repos=own_repos,
        public_repos=public_repos,
        stars_total=stars_total,
        followers=followers,
        repo_stars=repo_stars,
    )

    stats_changed = updated_html != original_html
    if stats_changed or args.force_date:
        today = datetime.now(timezone.utc).date()
        iso_date = today.isoformat()
        human_date = f"{today.day} {today.strftime('%B %Y')}"

        updated_html = re.sub(
            r'("dateModified"\s*:\s*")\d{4}-\d{2}-\d{2}(")',
            rf"\g<1>{iso_date}\g<2>",
            updated_html,
        )
        updated_html = re.sub(
            r'(<p class="sub fig-note">Figures snapshot from GitHub as of )\d{1,2} [A-Za-z]+ \d{4}(\.</p>)',
            rf"\g<1>{human_date}\g<2>",
            updated_html,
        )

        if SITEMAP_PATH.exists():
            original_sitemap = SITEMAP_PATH.read_text(encoding="utf-8")
            updated_sitemap = re.sub(
                r"(<loc>https://masfana\.github\.io/</loc>\s*<lastmod>)\d{4}-\d{2}-\d{2}(</lastmod>)",
                rf"\g<1>{iso_date}\g<2>",
                original_sitemap,
            )
            if updated_sitemap != original_sitemap:
                SITEMAP_PATH.write_text(updated_sitemap, encoding="utf-8")

    if updated_html != original_html:
        INDEX_PATH.write_text(updated_html, encoding="utf-8")


if __name__ == "__main__":
    main()
