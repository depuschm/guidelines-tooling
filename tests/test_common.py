import shutil
import subprocess
import sys

from helpers import SCRIPTS, RepositoryTest


class SettingsTest(RepositoryTest):
    def test_defaults_without_a_settings_file(self):
        common = self.load("common")
        self.assertEqual(common.SETTINGS, common.DEFAULTS)

    def test_own_settings_go_on_top_of_the_defaults(self):
        self.write("guidelines.toml", 'guideline_dirs = ["general", "bible"]\n'
                   '[sources]\noutage_statuses = [408]\n[sources.slow_hosts]\n"oca.org" = { requests = 1, pause = 1.5 }\n')
        settings = self.load("common").SETTINGS
        self.assertEqual(settings["guideline_dirs"], ["general", "bible"])
        self.assertEqual(settings["sources"]["outage_statuses"], [408])
        self.assertEqual(settings["sources"]["retry_statuses"], [502, 503, 504])
        self.assertEqual(sorted(settings["sources"]["slow_hosts"]), ["github.com", "oca.org"])

    def test_mistakes_in_the_settings_are_reported(self):
        for text, message in (('guideline_dir = ["general"]\n', "unknown setting guideline_dir"),
                              ("[sources]\nretries = [502]\n", "unknown setting sources.retries"),
                              ('guideline_dirs = "general"\n', "guideline_dirs must be a list")):
            self.write("guidelines.toml", text)
            with self.assertRaises(SystemExit) as raised:
                self.load("common")
            self.assertIn(message, str(raised.exception))

    def test_link_settings_combine_like_lychee(self):
        shared = self.load("common").link_settings()
        self.write("lychee.toml", 'user_agent = "own"\nexclude = ["^https://own/"]\n'
                   '[hosts."own"]\nheaders = { "User-Agent" = "plain" }\n')
        merged = self.load("common").link_settings()
        self.assertEqual(merged["user_agent"], "own")
        self.assertEqual(merged["exclude"], [*shared["exclude"], "^https://own/"])
        self.assertEqual(set(merged["hosts"]), {"github.com", "own"})
        self.assertEqual(merged["accept"], shared["accept"])


class RootTest(RepositoryTest):
    def ask_root(self):
        """The root that the scripts find when they're in tooling/ of the test repository."""
        shutil.copytree(SCRIPTS, self.root / "tooling" / "scripts", dirs_exist_ok=True)
        return subprocess.run([sys.executable, "-c", "import common; print(common.ROOT)"], text=True, capture_output=True,
                              cwd=self.root / "tooling" / "scripts", env={"PATH": ""})

    def test_the_repository_around_the_submodule_is_the_root(self):
        self.write("guidelines.toml", "")
        self.assertEqual(self.ask_root().stdout.strip(), str(self.root))

    def test_a_missing_settings_file_is_explained(self):
        done = self.ask_root()
        self.assertEqual(done.returncode, 1)
        self.assertIn("No guidelines.toml found", done.stderr)
