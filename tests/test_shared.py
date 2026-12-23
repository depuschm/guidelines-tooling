import os
import shutil
import subprocess
import sys

from helpers import TOOLING, RepositoryTest


class SharedTest(RepositoryTest):
    """templates/shared.py in a guidelines repository, with a local copy of the tooling in place of GitHub's."""

    def git(self, folder, *args):
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args], cwd=folder,
                              check=True, capture_output=True, text=True).stdout.strip()

    def setUp(self):
        super().setUp()
        self.source = self.root / "source"
        shutil.copytree(TOOLING / "scripts", self.source / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        self.git(self.root, "init", "-q", "-b", "main", "source")
        self.git(self.source, "add", ".")
        self.git(self.source, "commit", "-qm", "First")
        self.repository = self.root / "repository"
        self.write("repository/guidelines.toml", "")
        self.write("repository/general/a.md", "- No source\n")
        self.write("repository/.gitignore", "tooling/\n__pycache__/\n")
        shutil.copytree(TOOLING / "templates", self.repository / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shared = self.repository / "scripts" / "shared.py"
        text = shared.read_text(encoding="utf-8")
        self.assertIn('ADDRESS = "https://github.com/depuschm/guidelines-tooling"', text)
        shared.write_text(text.replace("https://github.com/depuschm/guidelines-tooling", self.source.as_uri()), encoding="utf-8")
        self.git(self.root, "init", "-q", "repository")
        self.git(self.repository, "add", ".")
        self.git(self.repository, "commit", "-qm", "Repository")
        self.tooling = self.repository / "tooling"

    def start(self, script="check_citations.py", **environment):
        env = {name: value for name, value in os.environ.items() if name not in ("GITHUB_ACTIONS", "GUIDELINES_ROOT")}
        return subprocess.run([sys.executable, str(self.repository / "scripts" / script)], cwd=self.root, text=True,
                              capture_output=True, env={**env, **environment})

    def change_source(self, text):
        script = self.source / "scripts" / "check_citations.py"
        script.write_text(text, encoding="utf-8")
        self.git(self.source, "commit", "-qam", "Change")

    def test_downloads_the_tooling_and_passes_on_the_result(self):
        done = self.start()
        self.assertEqual((done.returncode, done.stderr), (1, ""))
        self.assertIn("general/a.md:1: list item has no source link", done.stdout)
        self.assertEqual(self.git(self.repository, "status", "--porcelain"), "")

    def test_always_runs_the_newest_version(self):
        self.start()
        self.change_source('print("newer")\n')
        done = self.start()
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "newer\n", ""))

    def test_uses_the_last_version_when_updating_fails(self):
        self.start()
        shutil.rmtree(self.source)
        done = self.start()
        self.assertIn("list item has no source link", done.stdout)
        self.assertIn("Using the last downloaded version", done.stderr)

    def test_explains_when_there_is_nothing_to_run(self):
        shutil.rmtree(self.source)
        done = self.start()
        self.assertEqual(done.returncode, 1)
        self.assertIn("Couldn't download the shared scripts", done.stderr)

    def test_leaves_a_branch_alone(self):
        self.start()
        self.git(self.tooling, "switch", "-qc", "my-change")
        (self.tooling / "scripts" / "check_citations.py").write_text('print("mine")\n', encoding="utf-8")
        self.change_source('print("newer")\n')
        self.assertEqual(self.start().stdout, "mine\n")

    def test_replaces_a_former_submodule(self):
        self.git(self.repository, "-c", "protocol.file.allow=always", "submodule", "add", "-q", "-f", self.source.as_uri(), "tooling")
        self.git(self.tooling, "checkout", "-q", "--detach")
        self.change_source('print("newer")\n')
        self.assertEqual(self.start().stdout, "newer\n")

    def test_works_inside_a_git_hook_and_never_touches_the_repository_itself(self):
        before = self.git(self.repository, "rev-parse", "HEAD")
        self.start()
        self.change_source('print("newer")\n')
        done = self.start(GIT_DIR=str(self.repository / ".git"), GIT_WORK_TREE=str(self.repository))
        self.assertEqual(done.stdout, "newer\n")
        self.assertEqual(self.git(self.repository, "rev-parse", "HEAD"), before)

    def test_does_not_download_anything_on_github(self):
        shutil.copytree(self.source / "scripts", self.tooling / "scripts")
        shutil.rmtree(self.source)
        done = self.start(GITHUB_ACTIONS="true")
        self.assertIn("list item has no source link", done.stdout)
        self.assertEqual(done.stderr, "")

    def test_only_downloads_when_run_itself(self):
        done = self.start("shared.py")
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))
        self.assertTrue((self.tooling / "scripts" / "check_citations.py").exists())
