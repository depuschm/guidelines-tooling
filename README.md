# Guidelines tooling

Shared scripts, settings and GitHub Actions workflows for these repositories:

- [architecture-guidelines](https://github.com/depuschm/architecture-guidelines)
- [procedural-generation-guidelines](https://github.com/depuschm/procedural-generation-guidelines)
- [moral-guidelines](https://github.com/depuschm/moral-guidelines)
- [christian-guidelines](https://github.com/depuschm/christian-guidelines)

The repositories always use the newest version on `main`, so a change merged here reaches all of them at once. What differs between them stays in each repository, as settings.

## What's here

| Path | What it does |
| --- | --- |
| [scripts/check_citations.py](scripts/check_citations.py) | Checks that every rule and table row has a source link, and that relative links work |
| [scripts/verify_sources.py](scripts/verify_sources.py) | Checks that the sources in `sources.csv` are alive, not retired, and recently verified |
| [scripts/rank.py](scripts/rank.py) | Checks scores, rule IDs and sort order, and generates `SOURCES.md`, `RULES.md` and the checklists |
| [scripts/build_site.py](scripts/build_site.py) | Builds the website |
| [lychee.toml](lychee.toml) | Shared settings of the link checker |
| [zensical.toml](zensical.toml) | Shared settings of the websites |
| [requirements.txt](requirements.txt) | The version of Zensical that builds the websites |
| [guideline-checks.yml](.github/workflows/guideline-checks.yml) | Workflow with all checks, and the issue that reports a failed weekly check |
| [website.yml](.github/workflows/website.yml) | Workflow that builds and deploys the website |
| [skill-evals.yml](.github/workflows/skill-evals.yml) | Workflow that tests the skills with real models |
| [templates/](templates) | Small files that keep commands such as `python3 scripts/check_citations.py` working in each repository |

## Using it in a guidelines repository

1. Copy the files in [templates/](templates) to `scripts/`. Each of them runs the shared script of the same name through `shared.py`, which downloads this repository into `tooling/` and brings it up to date before each use. To use a different script in one repository, put that script there instead.
2. Add `tooling/` to `.gitignore`.
3. Add a `guidelines.toml` with the [settings](#settings).
4. Keep only the repository's own link settings in its `lychee.toml`, and its name, addresses and logo in its [`zensical.toml`](#website).
5. Call the shared [workflows](#workflows).
6. Add the repository to both lists in [ci.yml](.github/workflows/ci.yml) here, so that every change is tested with it before it's merged.

Before you use the link checker or build the website locally, download the newest version with `python3 scripts/shared.py`.

## Settings

`guidelines.toml` in the repository's root. Every setting is optional, and an unknown name is an error.

| Setting | Default | What it does |
| --- | --- | --- |
| `guideline_dirs` | `["general", "specific"]` | Folders whose rules and table rows need a source |
| `sources.still_checked` | `[]` | Addresses that the link check skips but the source check still requests. They start with one of these texts. |
| `sources.retry_statuses` | `[502, 503, 504]` | HTTP statuses that are requested again, up to three times in all |
| `sources.outage_statuses` | `[502, 503, 504]` | HTTP statuses that are listed as unreachable and don't fail the check, because an outage is usually temporary. The link check accepts the same ones (`accept` in `lychee.toml`). |
| `sources.wait_when_rate_limited` | `false` | Wait and try again when a site answers "too many requests" (HTTP 429) |
| `sources.slow_hosts` | github.com | Sites to request slowly: how many requests at once, and the pause in seconds after each |
| `ranking.highest_rule_level` | `"Strongly recommended"` | Name for key rules with a score of 9 or 10 |
| `ranking.lowest_rule_level` | `"Conditional"` | Name for key rules with a score of 1 to 5 |
| `ranking.tools_section` | `"How to check"` | Section of a page that lists tools or practices for its rules. Every entry there must name a rule ID. |
| `ranking.tools_label` | `"Checked by"` | Name for those tools in `RULES.md` and the checklists |
| `ranking.checklist_tools_label` | same as `tools_label` | Another name for them in the checklists |
| `ranking.statement_dirs` | `[]` | Folders where a list item is a statement without a score, unless it starts with a link |
| `ranking.legend_after_introduction` | `false` | Put the line that explains the scores after the whole introduction of a new page, instead of after its first paragraph |
| `ranking.cite_note`, `ranking.tools_note` | a general text | Lines in the introduction of `RULES.md`: how to cite rules, and what the tools are |
| `ranking.checklist_note`, `ranking.checklist_tools_note` | a general text | Lines in the introduction of each checklist: how to use it, and what the tools are |

For example:

```toml
guideline_dirs = ["general", "specific", "examples"]

[sources]
still_checked = ["https://slow.example.com/"]
outage_statuses = [502, 503, 504]

[sources.slow_hosts]
"busy.example.com" = { requests = 1, pause = 1.5 }
```

The link checker reads two files: the shared [lychee.toml](lychee.toml), then the repository's own. The lists `exclude` and `exclude_path` add up, so a repository can skip more than the shared file does, but not less. For other settings, the repository's file wins. `verify_sources.py` reads both files too, for the sites to skip, the client name and the addresses to request instead (`remap`).

To run the link check locally:

```bash
lychee --config tooling/lychee.toml --config lychee.toml './**/*.md'
```

## Website

`build_site.py` adds two files of the repository to the shared settings and steps. `zensical.toml` has the values that aren't in the shared [zensical.toml](zensical.toml). The logo is also the icon of the browser tab. Any icon of Zensical works.

```toml
[project]
site_name = "Example Guidelines"
site_description = "What the website is about."
site_url = "https://example.github.io/example-guidelines/"
repo_url = "https://github.com/example/example-guidelines"
repo_name = "example/example-guidelines"

[project.theme.icon]
logo = "lucide/compass"
```

`scripts/site_extras.py` is a Python file with the icons, and with whatever only this website has. Everything in it is optional:

| Name | What it does |
| --- | --- |
| `NAV_ICONS` | Sidebar icons: `"general/<page>.md"` for a general topic, `"<folder>"` for a folder in `specific/` |
| `AREA_ICONS` | Icons of the cards on the home page, by title |
| `SPECIFIC_LABEL`, `SPECIFIC_ICON` | Name of the section for `specific/` (default: Specific), and the icon of folders without their own |
| `EXTRA_PAGES`, `EXTRA_CSS`, `EXTRA_JAVASCRIPT` | Lists of more pages, style sheets and scripts |
| `cards(site)` | The cards of the home page between General and Checklists |
| `navigation(site)` | The navigation between General and Checklists |
| `page_icon(staged)` | The icon of any other page |
| `page_text(site, text, staged)` | Changes the text of a guideline page for the website |
| `write_assets(site)`, `is_site_file(path)` | Adds files to the website, and says which links lead to such files |

`site` is `build_site.py` itself, so that these functions can use its functions.

## Additions to rank.py

A repository can also add to `rank.py` with a `scripts/rank_extras.py`. Everything in it is optional:

| Name | What it does |
| --- | --- |
| `fixed_score(url)` | The score of a link that isn't kept in `sources.csv`, or `None` |
| `sources_note(count)` | Lines about these links for `SOURCES.md`, given how many there are |
| `generated_files()` | More files that `rank.py` generates, as `{path: content}` |

## Workflows

The workflows are called at `@main`, so they're always the newest version. The security audit asks for a fixed version instead, which makes sense for other people's code; the comment tells it that this is meant.

`.github/workflows/checks.yml`:

```yaml
name: Checks

on:
  push:
  pull_request:
  schedule:
    - cron: "17 6 * * 1" # weekly link-rot check, Mondays 06:17 UTC
  workflow_dispatch:

permissions:
  contents: read

jobs:
  guidelines:
    uses: depuschm/guidelines-tooling/.github/workflows/guideline-checks.yml@main # zizmor: ignore[unpinned-uses] our own code, always the newest
    permissions:
      contents: read
      issues: write # opens an issue when the weekly check fails
```

| Input | Default | What it does |
| --- | --- | --- |
| `extra-checks` | none | Commands to run after the citation and score checks, one per line |

Working links aren't checked again for two days, also after a run that failed. A new push stops the older link check of the same branch if it's still running, so that long checks don't pile up. A stopped check doesn't save its results, so leave enough time between pushes now and then for one check to finish.

Checks that need their own setup, such as a browser, belong in a job of their own in the repository.

`.github/workflows/site.yml`:

```yaml
name: Website

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  website:
    uses: depuschm/guidelines-tooling/.github/workflows/website.yml@main # zizmor: ignore[unpinned-uses] our own code, always the newest
    permissions:
      contents: read
      pages: write
      id-token: write
```

`.github/workflows/evals.yml`, started by hand because it costs API usage:

```yaml
name: Skill evals

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  evals:
    uses: depuschm/guidelines-tooling/.github/workflows/skill-evals.yml@main # zizmor: ignore[unpinned-uses] our own code, always the newest
    secrets:
      ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
```

Its inputs are `runs`, `model`, `judge-model`, `allow-tools` (one per line) and `max-cost-usd`.

## Changing something here

- A change reaches every repository as soon as it's merged. The checks here therefore run the shared workflows on the repositories themselves, with the new version: they check the citations and scores, build the website and read the link settings, but don't request links or sources. Merge only when they're green.
- The websites use a new version of Zensical from their next build on.
- The tag `v1.0.0` marks the first complete version. Nothing uses it.
- Add new behaviour as a setting that is off by default, so that an update doesn't change what the other repositories do.
- Run the tests before you open a pull request:

  ```bash
  python3 -m unittest discover -s tests
  ```

- To try a change in a guidelines repository first, switch its `tooling/` to a branch: `git -C tooling switch -c my-change`. A branch isn't updated automatically. Go back to the newest version with `git -C tooling switch --detach`.

## License

[MIT](LICENSE)
