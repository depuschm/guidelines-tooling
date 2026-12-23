#!/usr/bin/env python3
"""Runs the shared script of the same name from the tooling/ submodule (guidelines-tooling).

This file only keeps the usual command working. To change what the script does, change it in
https://github.com/depuschm/guidelines-tooling, or change this repository's settings in guidelines.toml.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tooling" / "scripts" / Path(__file__).name

if not SCRIPT.exists():  # a fresh clone has an empty tooling/ folder until the submodule is fetched
    print("Fetching the shared scripts into tooling/ ...", file=sys.stderr)
    subprocess.run(["git", "-C", str(ROOT), "submodule", "update", "--init", "tooling"], stdout=sys.stderr)
if not SCRIPT.exists():
    sys.exit(f"{SCRIPT} is missing. Run: git submodule update --init tooling")
sys.exit(subprocess.run([sys.executable, str(SCRIPT), *sys.argv[1:]]).returncode)
