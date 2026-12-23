import json
import tomllib

from helpers import RepositoryTest

FILES = {
    "zensical.toml": '# Own settings.\n\n[project]\nsite_name = "Test Guidelines"\nrepo_url = "https://github.com/me/test-guidelines"\n\n'
                     '[project.theme.icon]\nlogo = "lucide/compass"\n',
    "README.md": "# Test\n\nA tagline.\n\n**Read it as a website:** here\n\n## Checklists\n\nTick them. Really.\n\n## AI skills\n\n"
                 "| Skill |\n| --- |\n| [`review`](skills/review/SKILL.md) |\n\nSee [the data](rules.csv) and [Seeds](general/seeds.md#more).\n",
    "general/README.md": "# General\n\n## Topics\n\n### First group\n\n- [Seeds](seeds.md)\n\n## More\n\n- [Not a topic](../GLOSSARY.md)\n",
    "general/seeds.md": "# Seeds\n\nAn API and two APIs.\n\n## Key rules\n\n- `9` `SEED-1` **Rule.** Text.\n- `4` [Source](https://example.org/)\n",
    "general/_template.md": "# Template\n",
    "specific/README.md": "# Specific\n\n### Games\n\n- [Go](go/README.md)\n- [Chess](chess/README.md)\n",
    "specific/chess/README.md": "# Chess\n\n[Openings](openings.md)\n",
    "specific/chess/openings.md": "# Openings\n",
    "specific/go/README.md": "# Go\n",
    "RULES.md": "# Rules\n\n| ID |\n| --- |\n| `SEED-1` |\n\n## Retired IDs\n\n- `SEED-2`: Old.\n",
    "GLOSSARY.md": "# Glossary\n\n| Short | Long | Link |\n| --- | --- | --- |\n| API | Application programming interface | x |\n",
    "checklists/general.md": "# General checklist\n\n- [ ] `SEED-1` (9) Rule.\n",
    "skills/review/SKILL.md": "# Review\n", "evals/README.md": "# Evals\n", "docs/decisions/README.md": "# Decisions\n",
    "RANKING.md": "# Ranking\n", "SOURCES.md": "# Sources\n", "CONTRIBUTING.md": "# Contributing\n", "rules.csv": "id\n",
}
EXTRAS = '''
from pathlib import Path
SPECIFIC_LABEL = "Platforms"
NAV_ICONS = {"general/seeds.md": "lucide/sprout", "chess": "lucide/crown"}
AREA_ICONS = {"Games": "lucide/gamepad"}
EXTRA_PAGES = ["demos/README.md", "missing.md"]
EXTRA_CSS = ["assets/own.css"]
EXTRA_JAVASCRIPT = ["assets/own.js"]
def cards(site):
    return site.specific_cards() + [("Demos", "demos/README.md", "Try them.")]
def page_icon(staged):
    return "lucide/play" if staged.parts[0] == "demos" else None
def page_text(site, text, staged):
    return text + "Added.\\n"
def is_site_file(path):
    return path.suffix == ".html"
def write_assets(site):
    (site.STAGE / "assets" / "own.css").write_text("own")
def navigation(site):
    return [site.specific_navigation(), site.nav_group("Demos", [site.toml_string("demos/README.md")])]
'''


class BuildSiteTest(RepositoryTest):
    """The steps before Zensical itself, which isn't needed here: ci.yml builds the real websites."""

    def build(self, **files):
        for name, text in {**FILES, **files}.items():
            self.write(name, text)
        site = self.load("build_site")
        site.icon_svg = lambda name: f'<svg stroke="currentColor" id="{name}"/>'
        site.stage()
        self.config = tomllib.loads(site.write_config().read_text(encoding="utf-8"))["project"]
        return site

    def staged(self, name):
        return (self.root / "build" / "site-src" / name).read_text(encoding="utf-8")

    def test_the_home_page_gets_cards_and_loses_the_link_to_the_site(self):
        self.build()
        home = self.staged("index.md")
        self.assertIn("**[General](general/README.md)**\n\n    ---\n\n    [Seeds](general/seeds.md)\n", home)
        self.assertIn("**[Games](specific/README.md#games)**\n\n    ---\n\n    [Go](specific/go/README.md)\u00a0· [Chess](specific/chess/README.md)\n", home)
        self.assertIn("    Tick them.\n", home)
        self.assertIn("    [`review`](skills/review/README.md)\n", home)
        self.assertNotIn("Read it as a website", home)

    def test_links_rules_and_icons(self):
        self.build()
        self.assertIn("[the data](https://github.com/me/test-guidelines/blob/main/rules.csv) and [Seeds](general/seeds.md#more)", self.staged("index.md"))
        seeds = self.staged("general/seeds.md")
        self.assertTrue(seeds.startswith("---\nicon: lucide/file-text\n---\n"))
        self.assertIn('<span class="score score-high" title="Score 9 of 10">9</span> <span id="SEED-1"></span>`SEED-1` **Rule.**', seeds)
        self.assertIn('| <span id="SEED-1"></span>[`SEED-1`](general/seeds.md#SEED-1) |', self.staged("RULES.md"))
        self.assertIn("search:\n  exclude: true\n", self.staged("checklists/general.md"))
        self.assertEqual(json.loads(self.staged("assets/rule-index.json")), {"SEED-1": "general/seeds/", "SEED-2": "RULES/"})
        self.assertFalse((self.root / "build/site-src/general/_template.md").exists())
        self.assertIn("*[API]: Application programming interface\n*[APIs]: ", (self.root / "build/includes/abbreviations.md").read_text(encoding="utf-8"))
        self.assertEqual(self.staged("assets/favicon.svg"), '<svg stroke="#4051b5" id="lucide/compass"/>\n')

    def test_the_shared_settings_get_the_own_ones_and_the_navigation(self):
        self.build()
        self.assertEqual(self.config["site_name"], "Test Guidelines")
        self.assertEqual(self.config["theme"]["icon"]["logo"], "lucide/compass")
        self.assertEqual(self.config["theme"]["favicon"], "assets/favicon.svg")
        self.assertEqual(self.config["extra_css"], ["assets/scores.css"])
        self.assertEqual(self.config["nav"][:3], [
            {"Home": "index.md"}, {"General": ["general/README.md", "general/seeds.md"]},
            {"Specific": ["specific/README.md", {"Go": ["specific/go/README.md"]}, {"Chess": ["specific/chess/README.md", "specific/chess/openings.md"]}]}])

    def test_a_repository_can_add_its_own_parts(self):
        self.build(**{"scripts/site_extras.py": EXTRAS, "demos/README.md": "# Demos\n\n[One](one.html)\n", "demos/one.html": "x"})
        self.assertIn('id="lucide/gamepad"', self.staged("index.md"))
        self.assertIn("**[Demos](demos/README.md)**\n\n    ---\n\n    Try them.\n", self.staged("index.md"))
        self.assertIn("icon: lucide/sprout\n", self.staged("general/seeds.md"))
        self.assertTrue(self.staged("general/seeds.md").endswith("Added.\n"))
        self.assertIn("icon: lucide/crown\n", self.staged("specific/chess/README.md"))
        self.assertIn("icon: lucide/play\n---\n\n# Demos\n\n[One](../demos/one.html)\n", self.staged("demos/README.md"))
        self.assertEqual(self.staged("assets/own.css"), "own")
        self.assertEqual((self.config["extra_css"], self.config["extra_javascript"]),
                         (["assets/scores.css", "assets/own.css"], ["assets/rule-links.js", "assets/own.js"]))
        self.assertEqual([list(entry)[0] for entry in self.config["nav"]][2:4], ["Platforms", "Demos"])
