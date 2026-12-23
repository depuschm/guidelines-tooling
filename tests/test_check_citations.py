from helpers import RepositoryTest


class CitationsTest(RepositoryTest):
    def setUp(self):
        super().setUp()
        self.write("guidelines.toml", 'guideline_dirs = ["general", "examples"]\n')

    def test_passes_when_everything_has_a_source(self):
        self.write("general/a.md", "# A\n\n- Rule. ([Source](https://example.com/))\n\n"
                   "| Rule | Source |\n| --- | --- |\n| One | [Source](https://example.com/) |\n")
        self.assertEqual(self.run_script("check_citations.py"),
                         (0, "OK: 1 guideline files checked, every list item and table row has a source link.\n"))

    def test_finds_items_and_rows_without_a_source_in_the_guideline_folders_only(self):
        for folder in ("general", "examples", "docs"):
            self.write(f"{folder}/a.md", "- No source\n\n| Rule |\n| --- |\n| No source |\n")
        self.write("examples/_template.md", "- No source\n")
        code, output = self.run_script("check_citations.py")
        self.assertEqual(code, 1)
        for folder in ("general", "examples"):
            self.assertIn(f"{folder}/a.md:1: list item has no source link", output)
            self.assertIn(f"{folder}/a.md:5: table row has no source link", output)
        self.assertIn("4 problem(s) found", output)

    def test_finds_broken_relative_links_anywhere(self):
        self.write("docs/a.md", "[There](b.md) and [not there](c.md)\n")
        self.write("docs/b.md", "")
        code, output = self.run_script("check_citations.py")
        self.assertEqual(code, 1)
        self.assertIn("docs/a.md:1: broken relative link: c.md", output)
        self.assertIn("1 problem(s) found", output)

    def test_checks_only_the_named_files(self):
        self.write("general/bad.md", "- No source\n")
        good = self.write("general/good.md", "- [Source](https://example.com/)\n")
        self.assertEqual(self.run_script("check_citations.py", good)[0], 0)
