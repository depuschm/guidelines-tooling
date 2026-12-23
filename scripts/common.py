"""What the shared scripts have in common: which guidelines repository they work on, and its settings.

The scripts run on the repository around this checkout: the nearest folder above it with a guidelines.toml.
Set the environment variable GUIDELINES_ROOT to work on another folder, as the tests do.
"""

import copy
import csv
import os
import sys
import tomllib
from pathlib import Path

TOOLING = Path(__file__).resolve().parent.parent
SETTINGS_NAME = "guidelines.toml"

# Every setting and its default. The defaults switch nothing on that some repositories don't do, so a new
# setting changes nothing until a repository asks for it. README.md explains each one.
DEFAULTS = {
    "guideline_dirs": ["general", "specific"],
    "sources": {
        "still_checked": [],
        "retry_statuses": [502, 503, 504],
        "outage_statuses": [],
        "wait_when_rate_limited": False,
        "slow_hosts": {"github.com": {"requests": 2, "pause": 0.5}},
    },
}
# Lists that lychee adds up when it gets several settings files. For other settings the later file wins.
ADDED_LISTS = ("exclude", "exclude_path")


def find_root():
    override = os.environ.get("GUIDELINES_ROOT")
    if override:
        return Path(override).resolve()
    for folder in TOOLING.parents:
        if (folder / SETTINGS_NAME).is_file():
            return folder
    sys.exit(f"No {SETTINGS_NAME} found in the folders above {TOOLING}. Add one to the guidelines repository "
             "(see README.md in the tooling), or set GUIDELINES_ROOT.")


def read_toml(path):
    if not path.is_file():
        return {}
    with path.open("rb") as handle:
        return tomllib.load(handle)


def load_settings(path):
    """The repository's settings on top of the defaults. An unknown name is an error, so typos don't go unnoticed."""
    settings = copy.deepcopy(DEFAULTS)
    own = read_toml(path)
    sources = own.pop("sources", {})
    for values, known, where in ((own, DEFAULTS, ""), (sources, DEFAULTS["sources"], "sources.")):
        for name, value in values.items():
            if name not in known:
                sys.exit(f"{path}: unknown setting {where}{name}")
            if type(value) is not type(known[name]):
                sys.exit(f"{path}: {where}{name} must be a {type(known[name]).__name__}, like {known[name]!r}")
    settings["sources"]["slow_hosts"].update(sources.pop("slow_hosts", {}))
    settings["sources"].update(sources)
    settings.update(own)
    return settings


def link_settings():
    """The link checker's settings as it combines them itself: the shared lychee.toml, then the repository's."""
    merged = {}
    for path in (TOOLING / "lychee.toml", ROOT / "lychee.toml"):
        for name, value in read_toml(path).items():
            if name in ADDED_LISTS:
                merged[name] = merged.get(name, []) + value
            elif isinstance(value, dict):
                merged[name] = {**merged.get(name, {}), **value}
            else:
                merged[name] = value
    return merged


def load_sources():
    """The source registry: {url: {"score", "title", "verified"}}."""
    sources = {}
    path = ROOT / "sources.csv"
    if path.exists():
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                score = row["score"].strip()
                sources[row["url"].strip()] = {
                    "score": int(score) if score else None,
                    "title": row["title"].strip(),
                    "verified": (row.get("verified") or "").strip(),
                }
    return sources


ROOT = find_root()
SETTINGS = load_settings(ROOT / SETTINGS_NAME)
