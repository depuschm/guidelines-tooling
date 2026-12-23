#!/usr/bin/env python3
"""Runs the shared scripts of https://github.com/depuschm/guidelines-tooling, always in their newest version.

They're downloaded into tooling/, which git ignores, and brought up to date before each use. Without a network,
the last downloaded version is used. A script such as check_citations.py only calls run(__file__) from here.

Run this file itself to download or update tooling/, for example before using lychee or building the website:
  python3 scripts/shared.py

To try out a change to the tooling, switch tooling/ to a branch (git -C tooling switch -c my-change). A branch is
left alone; go back to the newest version with: git -C tooling switch --detach
"""

import os
import subprocess
import sys
from pathlib import Path

ADDRESS = "https://github.com/depuschm/guidelines-tooling"
TOOLING = Path(__file__).resolve().parent.parent / "tooling"
# A git hook sets these for its own repository, and they would point the commands below to the wrong one.
GIT_ENVIRONMENT = {name: value for name, value in os.environ.items()
                   if name not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")}


def git(*args):
    return subprocess.run(["git", *map(str, args)], env=GIT_ENVIRONMENT, capture_output=True, text=True)


def update():
    """Bring tooling/ up to date, or download it. Exits if there's no version to use at all."""
    if os.environ.get("GITHUB_ACTIONS"):
        return  # the shared workflows have already put the right version there
    if not (TOOLING / ".git").exists():
        done = git("clone", "--quiet", "--depth", 1, ADDRESS, TOOLING)
        if done.returncode == 0:
            done = git("-C", TOOLING, "switch", "--quiet", "--detach")
    elif git("-C", TOOLING, "symbolic-ref", "--quiet", "HEAD").returncode == 0:
        return  # on a branch: someone is working on the tooling
    else:
        done = git("-C", TOOLING, "fetch", "--quiet", "--depth", 1, ADDRESS, "main")
        if done.returncode == 0:
            done = git("-C", TOOLING, "checkout", "--quiet", "--detach", "FETCH_HEAD")
    if done.returncode == 0:
        return
    if not (TOOLING / "scripts").is_dir():
        sys.exit(f"Couldn't download the shared scripts from {ADDRESS}:\n{done.stderr.strip()}")
    print(f"Using the last downloaded version of the shared scripts, because updating failed:\n{done.stderr.strip()}",
          file=sys.stderr)


def run(file):
    """Run the shared script that has the same name as this file, with the same arguments."""
    update()
    script = TOOLING / "scripts" / Path(file).name
    sys.exit(subprocess.run([sys.executable, str(script), *sys.argv[1:]]).returncode)


if __name__ == "__main__":
    update()
