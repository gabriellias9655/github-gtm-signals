#!/usr/bin/env python3
"""Score public GitHub orgs for DevEx / platform outbound signals."""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from dataclasses import dataclass, asdict
from typing import Any

import requests

API = "https://api.github.com"
SESSION = requests.Session()
SESSION.headers.update({"Accept": "application/vnd.github+json"})


def auth_headers() -> dict[str, str]:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def get_json(path: str, params: dict[str, Any] | None = None) -> Any:
    url = f"{API}{path}"
    resp = SESSION.get(url, params=params or {}, headers=auth_headers(), timeout=30)
    if resp.status_code == 403 and "rate limit" in resp.text.lower():
        reset = int(resp.headers.get("X-RateLimit-Reset", time.time() + 60))
        wait = max(1, reset - int(time.time()) + 1)
        print(f"Rate limited. Sleeping {wait}s...", file=sys.stderr)
        time.sleep(wait)
        resp = SESSION.get(url, params=params or {}, headers=auth_headers(), timeout=30)
    resp.raise_for_status()
    return resp.json()


@dataclass
class OrgSignals:
    org: str
    score: int
    top_repo: str
    stars: int
    has_actions: bool
    repo_count: int
    recent_push_score: int
    notes: str


def list_org_repos(org: str, limit: int = 30) -> list[dict[str, Any]]:
    repos: list[dict[str, Any]] = []
    page = 1
    while len(repos) < limit:
        batch = get_json(
            f"/orgs/{org}/repos",
            {"per_page": min(100, limit - len(repos)), "page": page, "sort": "updated"},
        )
        if not batch:
            break
        repos.extend(batch)
        page += 1
        if len(batch) < 100:
            break
    return repos[:limit]


def repo_has_actions(owner: str, repo: str) -> bool:
    try:
        workflows = get_json(f"/repos/{owner}/{repo}/actions/workflows")
        return bool(workflows.get("total_count", 0))
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code in (403, 404):
            return False
        raise


def score_org(org: str) -> OrgSignals:
    repos = list_org_repos(org)
    if not repos:
        return OrgSignals(org, 0, "", 0, False, 0, 0, "No public repos or org not found")

    top = max(repos, key=lambda r: r.get("stargazers_count", 0))
    top_name = top.get("full_name", "")
    stars = int(top.get("stargazers_count", 0))
    repo_count = len(repos)

    # Recent activity: count repos pushed recently (proxy via current-year pushes)
    recent = sum(1 for r in repos if r.get("pushed_at", "").startswith("2026"))
    recent_push_score = min(100, recent * 5)

    owner, name = (top_name.split("/", 1) + [""])[:2]
    has_actions = repo_has_actions(owner, name) if owner and name else False

    score = 0
    score += min(30, stars // 1000)
    score += min(25, repo_count)
    score += 20 if has_actions else 0
    score += min(25, recent_push_score // 4)

    notes: list[str] = []
    if stars >= 5000:
        notes.append("high-visibility OSS")
    if has_actions:
        notes.append("GitHub Actions detected on top repo")
    if repo_count >= 20:
        notes.append("many active repos")
    if recent >= 10:
        notes.append("strong recent push activity")

    return OrgSignals(
        org=org,
        score=min(100, score),
        top_repo=top_name,
        stars=stars,
        has_actions=has_actions,
        repo_count=repo_count,
        recent_push_score=recent_push_score,
        notes="; ".join(notes) or "baseline activity",
    )


def write_csv(path: str, rows: list[OrgSignals]) -> None:
    fieldnames = list(asdict(rows[0]).keys()) if rows else []
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def main() -> None:
    parser = argparse.ArgumentParser(description="Score GitHub orgs for DevEx outbound signals")
    parser.add_argument("--orgs", nargs="+", required=True, help="GitHub org slugs, e.g. figma slack")
    parser.add_argument("-o", "--output", default="signals_output.csv", help="CSV output path")
    args = parser.parse_args()

    results: list[OrgSignals] = []
    for org in args.orgs:
        print(f"Scanning {org}...", file=sys.stderr)
        try:
            results.append(score_org(org.strip()))
        except requests.HTTPError as exc:
            print(f"  skip {org}: {exc}", file=sys.stderr)
        time.sleep(0.5)

    if not results:
        print("No results.", file=sys.stderr)
        sys.exit(1)

    write_csv(args.output, results)
    print(f"Wrote {len(results)} rows to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
