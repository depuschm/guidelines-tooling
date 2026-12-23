#!/usr/bin/env python3
"""Build the documentation website with Zensical.

Stages the repository's Markdown into build/site-src/, then builds build/site/:

- README.md becomes the home page, and SKILL.md files become their skill's index page. On the site,
  the home page starts with a grid of cards, one per area, generated from the indexes, and drops the
  README's link to the site. GitHub shows README.md without the cards, whose icons it couldn't render.
- Relative links to files that aren't part of the site (CSV files, scripts, LICENSE, …)
  are rewritten to their GitHub URLs, so no link breaks.
- Every rule gets an anchor, and rule IDs in RULES.md and the checklists link to it.
- Every row of RULES.md gets an anchor too, so RULES/#ID is a permanent link to each rule. Links to
  a rule ID on a page that no longer holds the rule are sent to its current page by
  assets/rule-links.js, using assets/rule-index.json. Links to a retired rule go to its entry in
  the "Retired IDs" list of RULES.md.
- The checklists are left out of search, because they repeat the rules of the guideline files.
- The abbreviations in GLOSSARY.md become tooltips on every page.
- Pages get their sidebar icon in front matter here, not in the source files, where GitHub would show
  it as a table.
- The navigation is generated from the indexes, so new files and folders appear automatically.
- "View source" links point at the repository file, also for pages the build renames.

The site's settings are the shared zensical.toml of the tooling with the repository's own zensical.toml
added. What only one repository has, such as its icons and extra sections, is in its scripts/site_extras.py
(see README.md in the tooling).

Usage: python3 scripts/build_site.py [--serve]    (needs `pip install -r requirements.txt`)
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from common import ROOT, SETTINGS, TOOLING, load_extras, read_toml

EXTRAS = load_extras("site_extras")
SITE_SETTINGS = ROOT / "zensical.toml"
REPO_URL = read_toml(SITE_SETTINGS)["project"]["repo_url"]
BUILD = ROOT / "build"
STAGE = BUILD / "site-src"
INCLUDES = BUILD / "includes"
LINK = re.compile(r"(\]\()([^)\s]+)(\))")
RULE_LINE = re.compile(r"^(\s*- `\d+` )`([A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-\d+)`", re.M)
SCORE_ITEM = re.compile(r"^(\s*- )`(\d+)` ", re.M)
SCORES_CSS = """/* Score chips, coloured by level (see RANKING.md). */
.score { display: inline-block; min-width: 1.6em; padding: 0 .35em; border-radius: .6em; font-size: .75em;
  font-weight: 700; text-align: center; line-height: 1.6; vertical-align: .1em; color: #fff; }
.score-high { background: #2e7d32; }
.score-mid { background: #1565c0; }
.score-low { background: #757575; }
"""
ID_CELL = re.compile(r"(?<![\[\w])`([A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-\d+)`(?!\])")
RULES_ROW = re.compile(r"^\| `([A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-\d+)` \|", re.M)
FAVICON_COLOUR = "#4051b5"
RETIRED_ITEM = re.compile(r"^- `([A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-\d+)`:", re.M)
DEFAULT_TOPIC_ICON = "lucide/file-text"
DEFAULT_FOLDER_ICON = "lucide/box"
DEFAULT_AREA_ICON = "lucide/layers"
# A no-break space keeps each separator on the line of the link before it.
SEPARATOR = "\u00a0· "
LIST_LINK = re.compile(r"^- \[([^\]]+)\]\(([^)\s]+)\)")
SKILL_ROW = re.compile(r"^\| \[`([^`]+)`\]\(([^)\s]+)\)")
RULE_LINKS_JS = """// Keep old links to a rule working after the rule moves to another page: if the address ends
// in a rule ID (#SEED-3) that isn't on this page, look up the rule's current page and go there.
(function () {
  var id = decodeURIComponent(location.hash.slice(1));
  if (!/^[A-Z][A-Z0-9]*(-[A-Z][A-Z0-9]*)*-[0-9]+$/.test(id) || document.getElementById(id)) return;
  var base = new URL(JSON.parse(document.getElementById("__config").textContent).base + "/", location.href);
  fetch(new URL("assets/rule-index.json", base))
    .then(function (response) { return response.json(); })
    .then(function (pages) { if (pages[id] !== undefined) location.replace(new URL(pages[id] + "#" + id, base)); });
})();
"""


def extra(name, default=None):
    """What the repository's site_extras.py defines under this name, or the default."""
    return getattr(EXTRAS, name, default)


def site_pages():
    """Map repository paths to staged paths for every page on the site."""
    pages = {Path("README.md"): Path("index.md")}
    for name in ("RANKING.md", "SOURCES.md", "RULES.md", "GLOSSARY.md", "CONTRIBUTING.md"):
        pages[Path(name)] = Path(name)
    for folder in (*SETTINGS["guideline_dirs"], "checklists", "docs/decisions"):
        for path in sorted((ROOT / folder).rglob("*.md")):
            relative = path.relative_to(ROOT)
            if not any(part.startswith("_") for part in relative.parts):
                pages[relative] = relative
    for path in sorted((ROOT / "skills").glob("*/*.md")):
        relative = path.relative_to(ROOT)
        pages[relative] = relative.with_name("README.md") if path.name == "SKILL.md" else relative
    for path in (*extra("EXTRA_PAGES", ()), "evals/README.md"):
        if (ROOT / path).exists():
            pages[Path(path)] = Path(path)
    return pages


def icon_svg(name):
    """The inline SVG of a theme icon such as lucide/compass, from the installed Zensical theme."""
    try:
        # The theme's own lookup, which Zensical's emoji extension uses too. Since Zensical 0.1,
        # the theme and its icons are in the zensical_ui package.
        from zensical_ui import get_theme_dir
    except ImportError:
        sys.exit("Zensical 0.1 or later is not installed: run pip install -r requirements.txt")
    svg = Path(get_theme_dir()) / ".icons" / f"{name}.svg"
    if not svg.exists():
        sys.exit(f"Icon {name} not found in the Zensical theme: pick another")
    return svg.read_text(encoding="utf-8").strip()


def heading_slug(heading):
    """The anchor that the toc extension gives a heading."""
    return re.sub(r"[\s-]+", "-", re.sub(r"[^\w\s-]", "", heading).strip().lower())


def sections(text):
    """Map each heading of a Markdown file (## or ###) to the lines under it."""
    found, current = {}, None
    for line in text.split("\n"):
        if line.startswith(("## ", "### ")):
            current = line.lstrip("#").strip()
            found[current] = []
        elif current:
            found[current].append(line)
    return found


def card_links(lines, folder):
    """The links of an index's list items, for a card of the home page."""
    return SEPARATOR.join(f"[{m.group(1)}]({folder}{m.group(2)})" for line in lines if (m := LIST_LINK.match(line)))


def list_under(index, heading):
    """The lines under a ## heading of an index page, with those of its ### subsections."""
    text = (ROOT / index).read_text(encoding="utf-8")
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0].split("\n")


def specific_cards():
    """One card per ### group of specific/README.md."""
    specific = (ROOT / "specific" / "README.md").read_text(encoding="utf-8")
    groups = sections(specific)
    return [(heading, f"specific/README.md#{heading_slug(heading)}", card_links(groups[heading], "specific/"))
            for heading in re.findall(r"^### (.+)$", specific, re.M)]


def areas():
    """(title, link, body) for each card of the home page, with repository-relative links."""
    found = [("General", "general/README.md", card_links(list_under("general/README.md", "Topics"), "general/"))]
    found += EXTRAS.cards(SITE) if extra("cards") else specific_cards()
    readme = sections((ROOT / "README.md").read_text(encoding="utf-8"))
    intro = next(line for line in readme["Checklists"] if line.strip())
    found.append(("Checklists", "#checklists", intro.split(". ")[0].rstrip(".") + "."))
    skills = SEPARATOR.join(f"[`{m.group(1)}`]({m.group(2)})" for line in readme.get("AI skills", []) if (m := SKILL_ROW.match(line)))
    if skills:
        found.append(("AI skills", "#ai-skills", skills))
    return found


def home_page(text):
    """The site's home page: README.md with the area cards after its tagline, without the link to the site."""
    cards = ['<div class="grid cards" markdown>', ""]
    for title_text, link, body in areas():
        icon = icon_svg(extra("AREA_ICONS", {}).get(title_text, DEFAULT_AREA_ICON))
        cards += [f'-   <span class="twemoji lg middle">{icon}</span> **[{title_text}]({link})**', "", "    ---", "", f"    {body}", ""]
    cards.append("</div>")
    paragraphs = [p for p in text.split("\n\n") if not p.startswith("**Read it as a website:**")]
    return "\n\n".join(paragraphs[:2] + ["\n".join(cards)] + paragraphs[2:])


def rewrite_links(text, source, staged, pages):
    """Point relative links at staged pages, or at GitHub for files that aren't on the site."""

    def replace(match):
        target = match.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            return match.group(0)
        path_part, _, fragment = target.partition("#")
        resolved = (ROOT / source.parent / path_part).resolve()
        try:
            repo_path = resolved.relative_to(ROOT)
        except ValueError:
            return match.group(0)
        anchor = f"#{fragment}" if fragment else ""
        if repo_path in pages:
            relative = Path(*[".."] * len(staged.parent.parts)) / pages[repo_path] if staged.parent.parts else pages[repo_path]
            return f"{match.group(1)}{relative.as_posix()}{anchor}{match.group(3)}"
        if extra("is_site_file") and EXTRAS.is_site_file(repo_path):
            # A file that write_assets copies to the site as it is, next to the staged pages.
            relative = Path(*[".."] * len(staged.parent.parts)) / repo_path if staged.parent.parts else repo_path
            return f"{match.group(1)}{relative.as_posix()}{anchor}{match.group(3)}"
        kind = "tree" if resolved.is_dir() else "blob"
        return f"{match.group(1)}{REPO_URL}/{kind}/main/{repo_path.as_posix()}{anchor}{match.group(3)}"

    return LINK.sub(replace, text)


def link_rule_ids(text, staged, rule_pages):
    """In RULES.md and checklists, link each rule ID to its anchor in the guideline file."""

    def replace(match):
        rule_id = match.group(1)
        if rule_id not in rule_pages:
            return match.group(0)
        target = Path(*[".."] * len(staged.parent.parts)) / rule_pages[rule_id] if staged.parent.parts else rule_pages[rule_id]
        return f"[`{rule_id}`]({target.as_posix()}#{rule_id})"

    return ID_CELL.sub(replace, text)


def score_chips(text):
    """Turn the leading `N` of list items into a coloured chip."""

    def replace(match):
        score = int(match.group(2))
        level = "high" if score >= 9 else "mid" if score >= 6 else "low"
        return f'{match.group(1)}<span class="score score-{level}" title="Score {score} of 10">{score}</span> '

    return SCORE_ITEM.sub(replace, text)


def stage():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    pages = site_pages()
    rule_pages = {}
    retired_pages = {}
    texts = {}
    for source, staged in pages.items():
        text = (ROOT / source).read_text(encoding="utf-8")
        if source == Path("README.md"):
            text = home_page(text)
        text = rewrite_links(text, source, staged, pages)
        if source.parts[0] in SETTINGS["guideline_dirs"]:
            for match in RULE_LINE.finditer(text):
                rule_pages[match.group(2)] = staged
            text = RULE_LINE.sub(lambda m: f'{m.group(1)}<span id="{m.group(2)}"></span>`{m.group(2)}`', text)
            text = score_chips(text)
            if extra("page_text"):
                text = EXTRAS.page_text(SITE, text, staged)
        texts[staged] = text
    for staged, text in texts.items():
        if staged.name == "RULES.md":
            text = RULES_ROW.sub(lambda m: f'| <span id="{m.group(1)}"></span>`{m.group(1)}` |', text)
            for match in RETIRED_ITEM.finditer(text):
                retired_pages[match.group(1)] = staged
            text = RETIRED_ITEM.sub(lambda m: f'- <span id="{m.group(1)}"></span>`{m.group(1)}`:', text)
        if staged.name == "RULES.md" or staged.parts[0] == "checklists":
            text = link_rule_ids(text, staged, rule_pages)
        front_matter = ""
        if staged.parts[0] == "checklists":
            front_matter += "search:\n  exclude: true\n"
        if staged == Path("index.md"):
            # The home page has no sidebar navigation of its own, so give its cards the width.
            front_matter += "hide:\n  - navigation\n"
        icon = nav_icon(staged)
        if icon:
            front_matter += f"icon: {icon}\n"
        if front_matter:
            text = f"---\n{front_matter}---\n\n{text}"
        target = STAGE / staged
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    assets = STAGE / "assets"
    assets.mkdir(exist_ok=True)
    (assets / "scores.css").write_text(SCORES_CSS, encoding="utf-8")
    (assets / "favicon.svg").write_text(favicon(), encoding="utf-8")
    (assets / "rule-links.js").write_text(RULE_LINKS_JS, encoding="utf-8")
    index = {rule_id: page_url(staged) for rule_id, staged in sorted({**retired_pages, **rule_pages}.items())}
    (assets / "rule-index.json").write_text(json.dumps(index, separators=(",", ":")) + "\n", encoding="utf-8")
    if extra("write_assets"):
        EXTRAS.write_assets(SITE)
    write_abbreviations()
    return pages


def favicon():
    """The site's logo in the theme's colour, as the icon of the browser tab."""
    logo = read_toml(SITE_SETTINGS)["project"]["theme"]["icon"]["logo"]
    return icon_svg(logo).replace("currentColor", FAVICON_COLOUR) + "\n"


def write_abbreviations():
    """Turn the GLOSSARY.md table into abbreviation definitions, which Zensical appends to every page."""
    text = "\n".join(path.read_text(encoding="utf-8") for path in STAGE.rglob("*.md"))
    definitions = []
    for line in (ROOT / "GLOSSARY.md").read_text(encoding="utf-8").split("\n"):
        cells = [cell.strip() for cell in line.split("|")[1:-1]]
        if len(cells) == 3 and re.fullmatch(r"[A-Z][A-Z0-9]+", cells[0]):
            definitions.append(f"*[{cells[0]}]: {cells[1]}")
            # "ADRs" doesn't match "ADR", so define the plurals that the pages use.
            if re.search(rf"\b{cells[0]}s\b", text):
                definitions.append(f"*[{cells[0]}s]: {cells[1]}")
    INCLUDES.mkdir(parents=True, exist_ok=True)
    (INCLUDES / "abbreviations.md").write_text("\n".join(definitions) + "\n", encoding="utf-8")


def nav_icon(staged):
    """The sidebar icon of a general topic or of the main page of a folder in specific/. The repository's
    site_extras.py can give icons to other pages."""
    parts = staged.parts
    icons = extra("NAV_ICONS", {})
    if len(parts) == 2 and parts[0] == "general" and staged.name != "README.md":
        return icons.get(staged.as_posix(), DEFAULT_TOPIC_ICON)
    if len(parts) == 3 and parts[0] == "specific" and staged.name == "README.md":
        return icons.get(parts[1], extra("SPECIFIC_ICON", DEFAULT_FOLDER_ICON))
    return EXTRAS.page_icon(staged) if extra("page_icon") else None


def page_url(staged):
    """The site URL of a staged page, relative to the site root."""
    if staged.name in ("index.md", "README.md"):
        folder = staged.parent.as_posix()
        return "" if folder == "." else folder + "/"
    return staged.with_suffix("").as_posix() + "/"


def title(path):
    for line in (STAGE / path).read_text(encoding="utf-8").split("\n"):
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def ordered_links(index):
    """Relative .md links in the order an index page lists them."""
    text = (STAGE / index).read_text(encoding="utf-8")
    found = []
    for target in re.findall(r"\]\(([^)#\s]+\.md)", text):
        path = (index.parent / target)
        normalised = Path(*[p for p in path.parts if p != "."])
        parts = []
        for part in normalised.parts:
            if part == ".." and parts:
                parts.pop()
            else:
                parts.append(part)
        candidate = Path(*parts)
        if (STAGE / candidate).exists() and candidate not in found:
            found.append(candidate)
    return found


def section(index, extra=()):
    """An index page followed by the pages it links to inside its folder, then any others."""
    folder = index.parent
    pages = [index]
    for path in list(ordered_links(index)) + sorted(extra):
        if path.parent == folder and path not in pages:
            pages.append(path)
    for path in sorted((STAGE / folder).glob("*.md")):
        relative = path.relative_to(STAGE)
        if relative not in pages:
            pages.append(relative)
    return pages


def toml_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def nav_entry(label, pages):
    items = ", ".join(toml_string(p.as_posix()) for p in pages)
    return f"{{ {toml_string(label)} = [{items}] }}"


def nav_group(label, entries):
    """A navigation group of entries that are TOML already."""
    return f"{{ {toml_string(label)} = [{', '.join(entries)}] }}"


def specific_navigation():
    """specific/README.md, then one group per folder in the order of the index."""
    index = Path("specific/README.md")
    folders = [nav_entry(title(folder), section(folder)) for folder in ordered_links(index)
               if folder.name == "README.md" and folder.parent.parts[:1] == ("specific",)]
    return nav_group(extra("SPECIFIC_LABEL", "Specific"), [toml_string(index.as_posix())] + folders)


def navigation():
    entries = ['{ "Home" = "index.md" }']
    entries.append(nav_entry("General", section(Path("general/README.md"))))
    entries += EXTRAS.navigation(SITE) if extra("navigation") else [specific_navigation()]
    checklists = sorted(p.relative_to(STAGE) for p in (STAGE / "checklists").glob("*.md"))
    checklists.sort(key=lambda p: (p.stem != "general", p.stem))
    if checklists:
        entries.append(nav_entry("Checklists", checklists))
    entries.append(nav_entry("Reference", [Path("RULES.md"), Path("SOURCES.md"), Path("GLOSSARY.md"), Path("RANKING.md")]))
    skills = sorted(p.relative_to(STAGE) for p in (STAGE / "skills").glob("*/README.md"))
    evals = [Path("evals/README.md")] if (STAGE / "evals" / "README.md").exists() else []
    if skills:
        entries.append(nav_entry("AI skills", skills + evals))
    entries.append(nav_entry("Decisions", section(Path("docs/decisions/README.md"))))
    entries.append('{ "Contributing" = "CONTRIBUTING.md" }')
    return "nav = [\n  " + ",\n  ".join(entries) + ",\n]\n"


def write_config():
    """The settings for the build: the shared ones, the repository's own, and those that depend on the pages."""
    styles = ["assets/scores.css", *extra("EXTRA_CSS", ())]
    scripts = ["assets/rule-links.js", *extra("EXTRA_JAVASCRIPT", ())]
    generated = (
        f'docs_dir = "site-src"\nsite_dir = "site"\nextra_css = {json.dumps(styles)}\n'
        f"extra_javascript = {json.dumps(scripts)}\n" + navigation()
    )
    own = SITE_SETTINGS.read_text(encoding="utf-8").split("[project]\n", 1)[1]
    shared = (TOOLING / "zensical.toml").read_text(encoding="utf-8")
    # The own file's [project] values join the shared ones, and its other tables go to the end.
    values, table, tables = own.partition("\n[")
    config = shared.replace("[project]\n", "[project]\n" + generated + values + "\n", 1) + table + tables
    snippets = f"pymdownx.snippets.base_path = [{toml_string(INCLUDES.as_posix())}]\n"
    config = config.replace("[project.markdown_extensions]\n", "[project.markdown_extensions]\n" + snippets, 1)
    path = BUILD / "zensical.toml"
    path.write_text(config, encoding="utf-8")
    return path


def fix_source_links(pages):
    """Point "view source" at the repository file for pages the build renames."""
    for source, staged in pages.items():
        html = BUILD / "site" / page_url(staged) / "index.html"
        if source == staged or not html.exists():
            continue
        text = html.read_text(encoding="utf-8")
        html.write_text(text.replace(f'{REPO_URL}/raw/main/{staged.as_posix()}"', f'{REPO_URL}/raw/main/{source.as_posix()}"'), encoding="utf-8")


def main():
    pages = stage()
    config = write_config()
    command = ["zensical", "serve" if "--serve" in sys.argv else "build", "--config-file", str(config)]
    if "--serve" in sys.argv:
        return subprocess.call(command)
    result = subprocess.call(command + ["--clean", "--strict"])
    if result == 0:
        fix_source_links(pages)
    return result


# site_extras.py gets this module, to use its functions.
SITE = sys.modules[__name__]

if __name__ == "__main__":
    sys.exit(main())
