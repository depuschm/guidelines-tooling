import os
import shutil
import subprocess
import sys

from helpers import TOOLING, RepositoryTest


class StarterTest(RepositoryTest):
    def git(self, folder, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args], cwd=folder, check=True,
                       capture_output=True, env=self.environment)

    def setUp(self):
        super().setUp()
        # git refuses submodules from local folders unless it's told otherwise.
        self.environment = {**os.environ, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.file.allow",
                            "GIT_CONFIG_VALUE_0": "always"}
        self.environment.pop("GUIDELINES_ROOT", None)
        tooling = self.root / "shared"
        shutil.copytree(TOOLING / "scripts", tooling / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        repository = self.root / "repository"
        repository.mkdir()
        for folder in (tooling, repository):
            self.git(folder, "init", "-q")
        self.git(tooling, "add", ".")
        self.git(tooling, "commit", "-qm", "Tooling")
        self.write("repository/guidelines.toml", "")
        self.write("repository/general/a.md", "- No source\n")
        (repository / "scripts").mkdir()
        shutil.copy(TOOLING / "templates" / "starter.py", repository / "scripts" / "check_citations.py")
        self.git(repository, "submodule", "add", "-q", str(tooling), "tooling")
        self.git(repository, "add", ".")
        self.git(repository, "commit", "-qm", "Repository")
        self.git(self.root, "clone", "-q", str(repository), "clone")

    def start(self, *args):
        return subprocess.run([sys.executable, "clone/scripts/check_citations.py", *args], cwd=self.root, text=True,
                              capture_output=True, env=self.environment)

    def test_a_fresh_clone_fetches_the_tooling_and_runs_the_shared_script(self):
        self.assertEqual(list((self.root / "clone" / "tooling").iterdir()), [])
        first = self.start()
        self.assertEqual(first.returncode, 1)
        self.assertIn("general/a.md:1: list item has no source link", first.stdout)
        self.assertIn("Fetching the shared scripts", first.stderr)
        self.assertEqual(self.start().stderr, "")

    def test_a_failed_fetch_is_explained(self):
        shutil.rmtree(self.root / "shared")
        done = self.start()
        self.assertEqual(done.returncode, 1)
        self.assertIn("Run: git submodule update --init tooling", done.stderr)
