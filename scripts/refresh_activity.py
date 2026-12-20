#!/usr/bin/env python3
"""Create a public-only activity snapshot; no third-party dependencies required."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

USER = "iron-prog"
API = "https://api.github.com"
ROOT = Path(__file__).resolve().parents[1]
LIMIT = 5


def github_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.netloc != "github.com":
        raise ValueError("Unexpected public GitHub URL")
    return value


def request_json(path: str, params: dict) -> dict | list:
    """Use the Actions token when available; never print or publish it."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "iron-prog-portfolio",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"{API}{path}?{urlencode(params)}"
    try:
        with urlopen(Request(url, headers=headers), timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        # A repository-scoped token can have restricted API access. Only query
        # explicitly public endpoints without it, never private resources.
        if token and error.code in (401, 403):
            headers.pop("Authorization")
            with urlopen(Request(url, headers=headers), timeout=30) as response:
                return json.load(response)
        raise


def search(query: str, fetch: Callable = request_json) -> dict:
    data = fetch("/search/issues", {
        "q": query, "sort": "updated", "order": "desc", "per_page": LIMIT,
    })
    if (
        not isinstance(data, dict)
        or data.get("incomplete_results") is not False
        or type(data.get("total_count")) is not int
        or data["total_count"] < 0
        or not isinstance(data.get("items"), list)
    ):
        raise ValueError("GitHub search returned an incomplete or unexpected result")
    return data


def format_pr(item: dict) -> dict:
    url = github_url(item["html_url"])
    parts = urlparse(url).path.strip("/").split("/")
    if len(parts) != 4 or parts[2] != "pull" or not parts[3].isdigit():
        raise ValueError("Unexpected pull request URL")
    if parts[0].casefold() == USER.casefold():
        raise ValueError("Unexpected self-owned repository in upstream search")
    return {
        "title": item["title"],
        "url": url,
        "repository": "/".join(parts[:2]),
        "number": int(parts[3]),
        "updated_at": item["updated_at"],
    }


def format_repos(items: list) -> list:
    excluded = {USER.lower(), f"{USER.lower()}.github.io"}
    result = []
    for item in items:
        if item.get("private") or item.get("fork") or item.get("archived"):
            continue
        if item["name"].lower() in excluded:
            continue
        url = github_url(item["html_url"])
        if urlparse(url).path.strip("/").split("/")[0].casefold() != USER.casefold():
            raise ValueError("Unexpected repository owner")
        result.append({
            "title": item["name"],
            "url": url,
            "language": item.get("language"),
            "updated_at": item["pushed_at"],
        })
        if len(result) >= LIMIT:
            break
    return result


def build_snapshot(fetch: Callable = request_json, now: Callable | None = None) -> dict:
    common = f"is:pr is:public -user:{USER}"
    authored = search(f"{common} author:{USER}", fetch)
    merged = search(f"{common} author:{USER} is:merged", fetch)
    reviewed = search(f"{common} reviewed-by:{USER} -author:{USER}", fetch)
    repos = fetch(f"/users/{USER}/repos", {
        "type": "owner", "sort": "pushed", "direction": "desc", "per_page": 100,
    })
    if not isinstance(repos, list):
        raise ValueError("GitHub returned an unexpected repository response")
    clock = now or (lambda: dt.datetime.now(dt.timezone.utc))
    return {
        "updated_at": clock().isoformat(),
        "counts": {
            "authored": authored["total_count"],
            "merged": merged["total_count"],
            "reviewed": reviewed["total_count"],
        },
        "merged": [format_pr(item) for item in merged["items"][:LIMIT]],
        "reviewed": [format_pr(item) for item in reviewed["items"][:LIMIT]],
        "repositories": format_repos(repos),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "site" / "activity.json")
    args = parser.parse_args()
    try:
        snapshot = build_snapshot()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_suffix(".tmp")
        temporary.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n")
        temporary.replace(args.output)
        print("Public GitHub activity snapshot refreshed.")
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, OSError) as error:
        # Do not emit authentication data or API response bodies.
        parser.exit(1, f"Activity refresh failed ({type(error).__name__}); existing snapshot unchanged.\n")


if __name__ == "__main__":
    main()
