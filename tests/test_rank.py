from helpers import RepositoryTest

PAGE = """# Seeds

What seeds are for.

<!-- rule-prefix: SEED -->

## References

- [Low](https://example.org/low): less useful.
- [High](https://example.org/high): the standard.

## Key rules

- `6` **Second rule.** Do this ([Low](https://example.org/low)).
- `9` **First rule.** Do that ([High](https://example.org/high)).

## How to check

- [A tool](https://example.org/low): checks `SEED-2`.
"""
SOURCES = "score,title,url,verified\n9,High,https://example.org/high,2026-01-01\n5,Low,https://example.org/low,2026-01-01\n"


class RankTest(RepositoryTest):
    def setUp(self):
        super().setUp()
        self.page = self.write("general/seeds.md", PAGE)
        self.write("sources.csv", SOURCES)

    def fix(self):
        code, output = self.run_script("rank.py", "fix")
        self.assertEqual(code, 0, output)
        return self.page.read_text(encoding="utf-8")

    def read(self, name):
        return (self.root / name).read_text(encoding="utf-8")

    def problems(self, *args):
        code, output = self.run_script("rank.py", *(args or ("check",)))
        self.assertEqual(code, 1, output)
        return output

    def test_fix_scores_sorts_and_numbers_and_then_check_passes(self):
        text = self.fix()
        self.assertLess(text.index("- `9` [High]"), text.index("- `5` [Low]"))
        self.assertLess(text.index("- `9` `SEED-2` **First rule.**"), text.index("- `6` `SEED-1` **Second rule.**"))
        self.assertIn("What seeds are for.\n\n> Entries are sorted by score from 1 to 10 ([criteria](../RANKING.md)): 9–10 start "
                      "here or strongly recommended, 6–8 recommended, 1–5 further reading or conditional.\n", text)
        self.assertIn("| `SEED-2` | 9 | Strongly recommended | First rule. | [High](https://example.org/high) | A tool |", self.read("RULES.md"))
        self.assertIn("- [ ] `SEED-2` (9) First rule. ([general/seeds](../general/seeds.md)) *Checked by: A tool.*", self.read("checklists/general.md"))
        self.assertEqual(self.run_script("rank.py", "check")[0], 0)

    def test_check_reports_without_changing_anything(self):
        output = self.problems()
        for message in ("has no score, but sources.csv says `5`", "key rule has no ID", "list is not sorted by score", "legend line", "RULES.md is out of date"):
            self.assertIn(message, output)
        self.assertEqual(self.page.read_text(encoding="utf-8"), PAGE)

    def test_removed_rules_are_retired_and_their_ids_not_reused(self):
        text = self.fix()
        self.page.write_text("\n".join(line for line in text.split("\n") if "SEED-1" not in line), encoding="utf-8")
        self.assertIn("- `SEED-1`: Second rule.", self.fix() and self.read("RULES.md"))
        self.page.write_text(self.page.read_text(encoding="utf-8").replace("- `9` `SEED-2`", "- `8` **New.** ([High](https://example.org/high)).\n- `9` `SEED-2`"), encoding="utf-8")
        self.assertIn("- `8` `SEED-3` **New.**", self.fix())

    def test_ids_that_dont_exist_are_reported(self):
        self.write("general/other.md", "# Other\n\nSee `SEED-7`.\n")
        self.assertIn("general/other.md:3: names rule `SEED-7`, which doesn't exist", self.problems("fix"))

    def test_an_entry_about_tools_must_name_a_rule(self):
        self.page.write_text(PAGE.replace(": checks `SEED-2`", ""), encoding="utf-8")
        self.assertIn('"How to check" entry names no rule ID', self.problems("fix"))

    def test_key_rules_outside_general_and_specific_are_reported(self):
        self.write("guidelines.toml", 'guideline_dirs = ["general", "specific", "traditions"]\n')
        self.write("traditions/x.md", "# X\n\n<!-- rule-prefix: XX -->\n\nText.\n\n## Key rules\n\n- `9` **No.** ([High](https://example.org/high)).\n")
        self.assertIn("key rules belong in general/ or specific/", self.problems("fix"))

    def test_statements_have_no_score(self):
        self.write("guidelines.toml", 'guideline_dirs = ["general", "examples"]\n[ranking]\nstatement_dirs = ["examples"]\n')
        page = self.write("examples/game.md", "# Game\n\nText.\n\n- `5` It does this ([Low](https://example.org/low)).\n- And that ([High](https://example.org/high)).\n\n"
                          "## References\n\n- [High](https://example.org/high): the source.\n")
        self.assertIn("a statement in examples/ has no score, remove `5`", self.problems())
        self.fix()
        self.assertIn("- It does this ([Low](https://example.org/low)).\n- And that", page.read_text(encoding="utf-8"))
        self.assertIn("- `9` [High]", page.read_text(encoding="utf-8"))

    def test_names_and_texts_come_from_the_settings(self):
        self.write("guidelines.toml", '[ranking]\nhighest_rule_level = "Fundamental"\nlowest_rule_level = "Situational"\nlegend_after_introduction = true\n'
                   'tools_section = "How to apply"\ntools_label = "Supported by"\ntools_note = "Note on tools."\ncite_note = "How to cite."\n'
                   'checklist_note = "How to use."\nchecklist_tools_label = "Automatable"\nchecklist_tools_note = "Note on automation."\n')
        self.page.write_text(PAGE.replace("How to check", "How to apply").replace("for.\n", "for.\n\nMore.\n"), encoding="utf-8")
        self.assertIn("More.\n\n<!-- rule-prefix: SEED -->\n\n> Entries are sorted by score from 1 to 10 ([criteria](../RANKING.md)): 9–10 start here or fundamental, 6–8 "
                      "recommended, 1–5 further reading or situational.\n\n## References", self.fix())
        rules, checklist = self.read("RULES.md"), self.read("checklists/general.md")
        for text in ("How to cite.\n", "Note on tools.\n", "| Source | Supported by |", "| Fundamental |"):
            self.assertIn(text, rules)
        for text in ("How to use.\n", "Note on automation.\n", "## Fundamental (9–10)", "*Automatable: A tool.*"):
            self.assertIn(text, checklist)

    def test_a_repository_can_add_its_own_parts(self):
        self.write("scripts/own_data.py", "SCORE = 7\n")
        self.write("scripts/rank_extras.py", "from pathlib import Path\n\nimport own_data\n\n"
                   "def fixed_score(url):\n    return own_data.SCORE if url.startswith('https://bible.example/') else None\n\n"
                   "def sources_note(count):\n    return [f'{count} passages.']\n\n"
                   "def generated_files():\n    return {Path(__file__).parent.parent / 'books.md': 'Books\\n'}\n")
        self.page.write_text(PAGE.replace("- [Low]", "- [John 3](https://bible.example/john): a passage.\n- [Low]", 1), encoding="utf-8")
        self.assertIn("- `7` [John 3]", self.fix())
        self.assertNotIn("bible.example", self.read("sources.csv"))
        self.assertIn("not here.\n\n1 passages.\n\n## Start here", self.read("SOURCES.md"))
        self.assertEqual(self.read("books.md"), "Books\n")
