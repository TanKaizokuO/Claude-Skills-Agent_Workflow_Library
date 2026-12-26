#!/usr/bin/env python3
"""Collect facts for suggesting updates to the GitHub profile repo.

Read-only. Uses the `gh` CLI (must be authenticated). Prints one JSON object:

    python3 scan.py <profile-repo-dir> [--days 60] [--no-links]

Sections:
  linked        every TanKaizokuO repo linked from README.md, with the `###`
                section it sits under, plus exists / archived / renamed /
                pushed_at / days_since_push / description / stars
  candidates    own non-fork public repos pushed in the last --days days that
                are NOT linked from the README, newest first
  stack         badge labels under "My Arsenal" vs. the languages of recently
                pushed repos
  assets        local files the README references but the repo lacks, and files
                in the repo root that the README never references
  links         non-200 external URLs found in the README (skipped with
                --no-links)
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ASSET_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp"}


def gh(*args: str) -> object:
    out = subprocess.run(["gh", *args], capture_output=True, text=True)
    if out.returncode != 0:
        return {"error": out.stderr.strip()}
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        return out.stdout


def days_since(iso: str | None) -> int | None:
    if not iso:
        return None
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - t).days


def sections(readme: str) -> list[tuple[str, str]]:
    """Split the README on `###` headings. Returns [(heading, body), ...]."""
    parts = re.split(r"^### +(.+)$", readme, flags=re.M)
    out = [("(top)", parts[0])]
    out += [(parts[i].strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
    return out


def url_status(url: str) -> int | str:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "profile-scan"})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.status
    except urllib.error.HTTPError as e:
        if e.code == 999:  # LinkedIn answers every bot with 999; the link is fine
            return 200
        if e.code in (403, 405):  # some hosts refuse HEAD
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "profile-scan"})
                with urllib.request.urlopen(req, timeout=12) as r:
                    return r.status
            except Exception as e2:  # noqa: BLE001
                return f"{type(e2).__name__}: {e2}"
        return e.code
    except Exception as e:  # noqa: BLE001
        return f"{type(e).__name__}: {e}"


def main() -> None:
    args = sys.argv[1:]
    if not args:
        sys.exit("usage: scan.py <profile-repo-dir> [--days N] [--no-links]")
    root = Path(args[0]).expanduser()
    days = int(args[args.index("--days") + 1]) if "--days" in args else 60
    check_links = "--no-links" not in args

    owner = gh("api", "user", "--jq", ".login")
    owner = owner.strip() if isinstance(owner, str) else "TanKaizokuO"

    readme = (root / "README.md").read_text()
    secs = sections(readme)

    # ---- repos linked from the README, with the section they appear in -------
    seen: dict[str, str] = {}
    for heading, body in secs:
        for o, name in re.findall(r"https://github\.com/([\w.-]+)/([\w.-]+)", body):
            key = f"{o}/{name}".lower()
            if key.endswith(".git"):
                key = key[:-4]
            seen.setdefault(key, heading)

    linked = []
    linked_names = set()
    for key, heading in seen.items():
        if key == f"{owner}/{owner}".lower():
            continue
        info = gh("api", f"repos/{key}")
        entry = {"repo": key, "section": heading}
        if isinstance(info, dict) and "error" not in info:
            entry["repo"] = info["full_name"]
            entry.update(
                exists=True,
                archived=info.get("archived"),
                private=info.get("private"),
                renamed_to=info["full_name"] if info["full_name"].lower() != key else None,
                pushed_at=info.get("pushed_at"),
                days_since_push=days_since(info.get("pushed_at")),
                description=info.get("description"),
                homepage=info.get("homepage"),
                stars=info.get("stargazers_count"),
            )
            linked_names.add(info["full_name"].lower())
        else:
            entry["exists"] = False
        linked_names.add(key)
        linked.append(entry)
    linked.sort(key=lambda e: (e["section"], e["repo"]))

    # ---- candidates ---------------------------------------------------------
    repos = gh(
        "repo", "list", owner, "--limit", "200", "--source", "--visibility", "public",
        "--json", "nameWithOwner,description,pushedAt,isArchived,stargazerCount,primaryLanguage,languages,repositoryTopics,homepageUrl",
    )
    repos = repos if isinstance(repos, list) else []

    recent = [
        r for r in repos
        if not r["isArchived"]
        and (days_since(r["pushedAt"]) or 10**6) <= days
        and r["nameWithOwner"].lower() != f"{owner}/{owner}".lower()
    ]

    def langs_of(r: dict) -> list[str]:
        ls = r.get("languages") or []
        if ls and "node" in ls[0]:
            return [l["node"]["name"] for l in ls][:5]
        return [l.get("name") for l in ls][:5]

    candidates = [
        {
            "repo": r["nameWithOwner"],
            "description": r["description"],
            "pushed_at": r["pushedAt"],
            "days_since_push": days_since(r["pushedAt"]),
            "stars": r["stargazerCount"],
            "languages": langs_of(r),
            "topics": [t.get("name") for t in (r.get("repositoryTopics") or [])],
        }
        for r in sorted(recent, key=lambda r: r["pushedAt"], reverse=True)
        if r["nameWithOwner"].lower() not in linked_names
    ]

    # ---- stack --------------------------------------------------------------
    not_langs = {"HTML", "CSS", "SCSS", "Jinja", "Dockerfile", "CMake", "Makefile",
                 "Jupyter Notebook", "Procfile", "Batchfile", "PowerShell", "Nix", "TeX"}
    lang_bytes: Counter[str] = Counter()
    for r in recent:
        for l in r.get("languages") or []:
            name = l.get("node", {}).get("name") or l.get("name")
            size = l.get("size", 0)
            if name and name not in not_langs:
                lang_bytes[name] += size or 1

    all_langs = {
        (l.get("node", {}).get("name") or l.get("name"))
        for r in repos for l in (r.get("languages") or [])
    } - not_langs

    arsenal = next((b for h, b in secs if h.lower().startswith("my arsenal")), "")
    listed = re.findall(r'alt="([^"]+)"\s+src="https://img\.shields\.io', arsenal)

    total = sum(lang_bytes.values()) or 1
    stack = {
        "badges_in_arsenal": listed,
        "recent_repo_languages": [
            {"language": k, "share_pct": round(100 * v / total, 1)} for k, v in lang_bytes.most_common(12)
        ],
        # only badges that name a language this owner actually writes can be
        # "unused"; framework and tool badges (Docker, AWS, RAG) never appear
        # in GitHub's language stats
        "listed_but_unused_recently": [x for x in listed if x in all_langs and x not in lang_bytes],
        "used_but_not_listed": [
            k for k, v in lang_bytes.most_common() if k not in listed and 100 * v / total >= 3
        ],
    }

    # ---- assets -------------------------------------------------------------
    refs = set(re.findall(r'(?:src|srcset)="\./([^"]+)"', readme))
    refs |= {m for m in re.findall(r"\]\(\./([^)\s]+)\)", readme)}
    present = {
        p.name for p in root.iterdir()
        if p.is_file() and p.suffix.lower() in ASSET_SUFFIXES
    }
    assets = {
        "referenced_but_missing": sorted(r for r in refs if not (root / r).exists()),
        "present_but_unreferenced": sorted(present - refs),
    }

    # ---- links --------------------------------------------------------------
    urls = sorted({u.rstrip(".,") for u in re.findall(r'https://[^\s"\')<>]+', readme)})
    links: object
    if check_links:
        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(url_status, urls))
        links = [{"url": u, "status": s} for u, s in zip(urls, statuses) if s != 200]
    else:
        links = "skipped (--no-links)"

    print(json.dumps(
        {
            "owner": owner,
            "window_days": days,
            "linked": linked,
            "candidates": candidates,
            "stack": stack,
            "assets": assets,
            "links_not_ok": links,
            "urls_checked": len(urls) if check_links else 0,
        },
        indent=2,
    ))


if __name__ == "__main__":
    main()
