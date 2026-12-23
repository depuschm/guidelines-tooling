"""Small guidelines repositories for the tests, and a way to load the shared scripts for one of them."""

import importlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLING = Path(__file__).resolve().parent.parent
SCRIPTS = TOOLING / "scripts"


class RepositoryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_script(self, name, *args):
        """Run a shared script on the test repository. Returns (exit code, output)."""
        done = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              env={**os.environ, "GUIDELINES_ROOT": str(self.root)})
        return done.returncode, done.stdout

    def load(self, name):
        """Import a shared script for the test repository. It reads the settings when it's imported."""
        with mock.patch.dict(os.environ, GUIDELINES_ROOT=str(self.root)), mock.patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            for module in ("common", name):
                sys.modules.pop(module, None)
            return importlib.import_module(name)
