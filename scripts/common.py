"""What the shared scripts have in common: which guidelines repository they work on, and its settings.

The scripts run on the repository around this folder: the nearest folder above it with a guidelines.toml.
Set the environment variable GUIDELINES_ROOT to work on another folder, as the tests do.
"""

import copy
import csv
import importlib.util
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
    "ranking": {
        "highest_rule_level": "Strongly recommended",
        "lowest_rule_level": "Conditional",
        "statement_dirs": [],
        "legend_after_introduction": False,
        "tools_section": "How to check",
        "tools_label": "Checked by",
        "tools_note": "*Checked by* lists tools from the files' \"How to check\" sections that check the rule automatically.",
        "cite_note": "Cite rules by ID in reviews, decision records and pull requests.",
        "checklist_note": "Copy this list into a review or a project kickoff and tick what applies.",
        "checklist_tools_label": "",
        "checklist_tools_note": "*Checked by* names tools that can check the rule automatically (see the file's \"How to check\" section).",
    },
}
PARTS = [name for name, value in DEFAULTS.items() if isinstance(value, dict)]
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

    def check(values, known, where):
        for name, value in values.items():
            if name not in known:
                sys.exit(f"{path}: unknown setting {where}{name}")
            if type(value) is not type(known[name]):
                sys.exit(f"{path}: {where}{name} must be a {type(known[name]).__name__}, like {known[name]!r}")

    check(own, DEFAULTS, "")
    for part in PARTS:
        values = own.pop(part, {})
        check(values, DEFAULTS[part], f"{part}.")
        for name, value in values.items():
            if isinstance(value, dict):
                settings[part][name].update(value)
            else:
                settings[part][name] = value
    settings.update(own)
    return settings


def load_extras(name):
    """The repository's own additions to a shared script, scripts/<name>.py, or None. It can import the other
    scripts of the repository."""
    path = ROOT / "scripts" / f"{name}.py"
    if not path.is_file():
        return None
    sys.path.append(str(path.parent))  # at the end, so that the shared modules come first
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
