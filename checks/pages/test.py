"""Assertions over the rendered site. Run by checks/pages.nix.

Three kinds, cheapest first: the staging tree's frontmatter, the rendered HTML
and stylesheet as text, and the layout as a browser computes it. Use the
browser for anything a stylesheet can get wrong while still containing the
right words.
"""

import gzip
import html
import json
import os
import re
import shutil
import subprocess
import threading
import unittest
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path

import yaml

WORK = Path.cwd() / "work"
NOTES = {
    "on-gates": ("On Gates", "MARKER-PUBLISHED-BODY"),
    "on-boundaries": ("On Boundaries", "MARKER-BOUNDARIES-BODY"),
    "on-money": ("On Money", "MARKER-MONEY-BODY"),
    "on-sections": ("On Sections", "MARKER-SECTIONS-BODY"),
    "on-sidenotes": ("On Sidenotes", "MARKER-SIDENOTES-BODY"),
}
GATES_THESIS = "A gate that only builds proves the wrong thing."


class Garden:
    """A vault, and what the pipeline makes of it."""

    def __init__(self, name):
        self.root = WORK / name
        self.vault = self.root / "vault"
        self.content = self.root / "content"
        self.site = self.root / "site"
        self.ledger = self.root / "dates.json"
        shutil.copytree(os.environ["VAULT"], self.vault)
        for path in [self.vault, *self.vault.rglob("*")]:
            path.chmod(0o755 if path.is_dir() else 0o644)

    def stage(self):
        self._run(
            "python3",
            f"{os.environ['FILTER']}/publish-filter.py",
            self.vault,
            self.content,
            self.ledger,
            os.environ["IGNORE"],
        )
        return self

    def render(self):
        shutil.rmtree(self.site, ignore_errors=True)
        self._run(os.environ["RENDERER"], self.content, self.site)
        return self

    @staticmethod
    def _run(*command):
        done = subprocess.run(command, capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(f"{command[0]} failed:\n{done.stdout}{done.stderr}")

    def file(self, url):
        """The file a URL is answered with, or None. As lib/serve.nix routes."""
        path = self.site / url.strip("/")
        for candidate in (path / "index.html", path):
            if candidate.is_file():
                return candidate
        return None

    def page(self, url):
        found = self.file(url)
        assert found, f"{url} is not on the site"
        return found.read_text()

    def front(self, slug):
        return yaml.safe_load(
            (self.content / f"{slug}.md").read_text().split("\n---\n", 1)[0]
        )

    def dates(self):
        return json.loads(self.ledger.read_text())


class Browser:
    """Headless Chromium on the site, over HTTP so root-relative URLs work."""

    # A probe calls report(value) once. It polls with setTimeout and never
    # requestAnimationFrame: under virtual time a frame may never be produced.
    REPORT = """<script>function report(value) {
      var out = document.createElement("pre");
      out.id = "PROBE";
      out.textContent = "@@" + JSON.stringify(value) + "@@";
      document.body.appendChild(out);
    }
    %s</script></body>"""

    def __init__(self, garden):
        self.probe = None
        browser = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                found = garden.file(self.path.split("?")[0])
                body = (found or garden.site / "404.html").read_bytes()
                kind = guess_type(str(found or "404.html"))[0]
                if kind == "text/html" and browser.probe:
                    script = Browser.REPORT % browser.probe
                    body = body.replace(b"</body>", script.encode(), 1)
                self.send_response(200 if found else 404)
                self.send_header("Content-Type", kind or "application/octet-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def dom(self, url, window="1600,1200", *flags):
        done = subprocess.run(
            [
                "chromium",
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--virtual-time-budget=30000",
                f"--window-size={window}",
                *flags,
                "--dump-dom",
                f"http://127.0.0.1:{self.server.server_port}{url}",
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert done.returncode == 0, done.stderr[-2000:]
        return done.stdout

    def measure(self, url, probe, window="1600,1200"):
        self.probe = probe
        try:
            dom = self.dom(url, window)
        finally:
            self.probe = None
        found = re.search(r'<pre id="PROBE">@@(.*?)@@', dom, re.S)
        assert found, f"the probe on {url} never reported"
        return json.loads(html.unescape(found.group(1)))


def setUpModule():
    global garden, browser, css
    garden = Garden("garden").stage().render()
    browser = Browser(garden)
    link = re.search(r'href="([^"]*main\.[^"]*\.css)"', garden.page("/"))
    assert link, "the home page links no fingerprinted stylesheet"
    css = garden.page(link.group(1))


class Case(unittest.TestCase):
    maxDiff = None

    # The stock messages print the whole page.
    def assertIn(self, member, container, msg=None):
        if member not in container:
            self.fail(f"{member!r} not found: {msg or str(container)[:200]}")

    def assertNotIn(self, member, container, msg=None):
        if member in container:
            self.fail(f"{member!r} found: {msg or str(container)[:200]}")

    def has(self, pattern, text, why):
        """The match, or a failure that says why it matters."""
        found = re.search(pattern, text, re.S)
        if not found:
            self.fail(f"{why}\n  no match for: {pattern}")
        return found

    def lacks(self, pattern, text, why):
        found = re.search(pattern, text, re.S)
        if found:
            self.fail(f"{why}\n  found: {found.group(0)[:200]}")

    def rule(self, selector, declaration, why):
        """The stylesheet has a rule for `selector` containing `declaration`."""
        self.has(rf"{selector}\s*{{[^}}]*{declaration}", css, why)

    def no_rule(self, selector, declaration, why):
        self.lacks(rf"{selector}\s*{{[^}}]*{declaration}", css, why)


class StagingTree(Case):
    """The interface between the filter and the renderer."""

    def test_only_published_notes_under_their_slugs(self):
        self.assertEqual(
            {p.name for p in garden.content.iterdir()},
            {"bonsai.html", "index.md"} | {f"{slug}.md" for slug in NOTES},
        )

    def test_no_wikilink_survives(self):
        for path in garden.content.glob("*.md"):
            self.assertNotIn("[[", path.read_text(), path)
        for path in garden.site.rglob("*.html"):
            # The 404's script has arrays of arrays.
            page = re.sub(r"<script.*?</script>", "", path.read_text(), flags=re.S)
            self.assertNotIn("[[", page, path)

    def test_every_note_carries_what_the_templates_read(self):
        for slug in ["index", *NOTES]:
            with self.subTest(slug):
                front = garden.front(slug)
                self.assertIn(front["maturity"], ["seedling", "sapling", "evergreen"])
                self.assertIsInstance(front["maturity_score"], (int, float))
                self.assertIsInstance(front["word_count"], int)
                self.assertIsInstance(front["reading_time"], int)
                self.assertIsInstance(front["sections"], list)

    def test_section_words_are_distinct(self):
        # Otherwise the section map's proportions prove nothing below.
        words = [s["words"] for s in garden.front("on-sections")["sections"]]
        self.assertEqual(len(words), 4)
        self.assertEqual(len(set(words)), 4, words)

    def test_handwritten_maturity_wins(self):
        front = garden.front("on-money")
        self.assertEqual(front["maturity"], "evergreen")
        self.assertLess(front["maturity_score"], 1.5, "the override proves nothing")

    def test_topic_and_hue(self):
        # The hues are written out, not recomputed: this says the mapping has
        # not moved under a reader who has learned it.
        for slug, topic, hue in [
            ("on-money", "lighting", "2"),
            ("on-sidenotes", "slip-box", "4"),
            ("on-gates", "essays", "6"),
            ("index", "", ""),
        ]:
            with self.subTest(slug):
                front = garden.front(slug)
                self.assertEqual((front["topic"], front["hue"]), (topic, hue))


class Ledger(Case):
    """Dates and revisions, across a change to the vault."""

    @classmethod
    def setUpClass(cls):
        cls.edited = Garden("edited").stage()
        cls.before = cls.edited.dates()
        note = cls.edited.vault / "_Reference/Lighting/on-money.md"
        note.write_text(note.read_text() + "\nMARKER-REVISED-BODY\n")
        # Not today, or a rename that lost the date would land on the same one.
        ledger = cls.edited.dates()
        ledger["on-gates"]["published"] = "2001-01-01"
        cls.edited.ledger.write_text(json.dumps(ledger))
        essays = cls.edited.vault / "essays"
        (essays / "on-gates.md").rename(essays / "on-gates-renamed.md")
        cls.edited.stage().render()

    def test_only_the_edited_note_is_revised(self):
        after = self.edited.dates()
        self.assertEqual(self.before["on-money"]["revisions"], 0)
        self.assertEqual(after["on-money"]["revisions"], 1)
        for key in ["on boundaries", "on-sidenotes", "on-gates-renamed"]:
            self.assertEqual(after[key]["revisions"], 0, key)

    def test_a_renamed_note_keeps_its_date(self):
        after = self.edited.dates()
        self.assertNotIn("on-gates", after)
        self.assertEqual(after["on-gates-renamed"]["published"], "2001-01-01")

    def test_an_edited_note_shows_one_date_when_narrow_and_two_when_wide(self):
        # Two dates do not fit the line under the title on a phone.
        page = self.edited.page("/on-gates-renamed/")
        line = self.has(r'<p class="dateline">(.*?)</p>', page, "no dateline").group(1)
        self.assertIn("updated", line)
        self.assertNotIn("2001-01-01", line)
        facts = self.has(r'<dl class="margin-facts">(.*?)</dl>', page, "no facts")
        self.assertIn('datetime="2001-01-01"', facts.group(1))


class Links(Case):
    def test_every_note_is_a_page(self):
        for slug, (_, marker) in NOTES.items():
            self.assertIn(marker, garden.page(f"/{slug}/"))
        self.assertNotIn("MARKER-PUBLISHED-BODY", garden.page("/"))

    def test_old_vault_paths_redirect(self):
        # The alias is the URL that was served, not the raw vault path.
        for slug in ["on-gates", "on-boundaries"]:
            self.has(rf"url=\S*/{slug}/", garden.page(f"/essays/{slug}/"), slug)
        self.assertIsNone(garden.file("/essays/On Boundaries"))

    def test_published_link(self):
        page = garden.page("/on-gates/")
        self.has(r'href="/on-boundaries/"', page, "no link, with its trailing slash")
        self.assertIn("the boundary essay", page)
        self.assertIn("MARKER-THESIS-BOUNDARIES", page, "a bare link has no thesis")

    def test_unpublished_link_is_plain_text(self):
        page = garden.page("/on-gates/")
        self.assertIn("Rates And Figures", page)
        self.assertNotIn("rates-and-figures", page)

    def test_heading_and_block_links(self):
        # The filter writes the fragment and Hugo writes the id. What matters
        # is that they agree, not what they agree on.
        page = garden.page("/on-gates/")
        fragment = self.has(r'href="/on-boundaries/#([^"]+)"', page, "no fragment")
        self.assertIn(f'id="{fragment.group(1)}"', garden.page("/on-boundaries/"))
        self.has(r'<a href="#some-section" class="link-section">', page, "same note")
        self.assertIn("the boundary block", page)
        self.assertNotIn("#someblock", page)
        self.assertNotIn("markerblockid", page)

    def test_headings_link_to_themselves(self):
        page = garden.page("/on-boundaries/")
        found = self.has(
            r'<h2 id="([^"]+)">[^\n]*?<a class="heading-anchor" href="#([^"]+)"',
            page,
            "no heading anchor",
        )
        self.assertEqual(found.group(1), found.group(2))
        self.assertIn('aria-label="Link to this section"', page)

    def test_backlinks(self):
        page = garden.page("/on-boundaries/")
        self.assertIn('class="backlinks"', page)
        self.assertIn('<a href="/on-gates/">On Gates</a>', page)
        self.assertIn(GATES_THESIS, page)
        # Only the landing page links on-gates, and that is not a citation.
        self.assertNotIn('class="backlinks"', garden.page("/on-gates/"))

    def test_links_carry_the_targets_maturity_and_topic(self):
        page = garden.page("/on-gates/")
        for slug, stage, topic in [
            ("on-money", "evergreen", "topic-lighting hue-2"),
            ("on-sidenotes", "sapling", "topic-slip-box hue-4"),
            ("on-boundaries", "seedling", "topic-essays hue-6"),
        ]:
            link = f'<a href="/{slug}/" data-maturity="{stage}" class="{topic}">'
            self.assertIn(link, page)
            self.assertIn(f'href="#mark-{stage}"', page)
        # External and dead links are plain anchors with nothing inside.
        self.has(r'<a href="https://example\.invalid">[^<]*</a>', page, "external")
        self.has(r'<a href="/no-such-page/">[^<]*</a>', page, "dead")

    def test_no_value_was_rejected_by_the_template_escaper(self):
        # Go writes ZgotmplZ in place of the value and reports success.
        for path in garden.site.rglob("*.html"):
            self.assertNotIn("ZgotmplZ", path.read_text(), path)


class NotesIndex(Case):
    def test_lists_every_note_with_its_mark(self):
        page = garden.page("/notes/")
        for slug, (title, _) in NOTES.items():
            front = garden.front(slug)
            self.has(
                rf'<a href="/{slug}/" class="topic-{front["topic"]} '
                rf'hue-{front["hue"]}">{title}<svg class="mark"[^>]*>'
                rf'<use href="#mark-{front["maturity"]}"',
                page,
                f"{title} is not listed with its mark",
            )
        self.assertIn(GATES_THESIS, page)
        self.assertIn("MARKER-THESIS-BOUNDARIES", page)

    def test_newest_first(self):
        page = garden.page("/notes/")
        oldest = page.index('<a href="/on-money/"')
        for slug in NOTES.keys() - {"on-money"}:
            self.assertLess(page.index(f'<a href="/{slug}/"'), oldest, slug)

    def test_rows_carry_dates_only(self):
        lines = re.findall(
            r'<p class="dateline">(.*?)</p>', garden.page("/notes/"), re.S
        )
        self.assertEqual(len(lines), len(NOTES))
        for line in lines:
            self.assertNotIn("min read", line)
            self.assertNotIn("#mark-", line)

    def test_is_in_the_footer_and_not_the_feed(self):
        self.assertIn('href="/notes/"', garden.page("/"))
        self.assertNotIn("All notes", garden.page("/index.xml"))


class Sprites(Case):
    """An icon naming a symbol the page does not define draws nothing."""

    def test_every_icon_is_defined_on_its_page(self):
        for path in garden.site.rglob("*.html"):
            page = path.read_text()
            for symbol in set(re.findall(r'<use href="#([^"]+)"', page)):
                self.assertIn(f'id="{symbol}"', page, path)

    def test_marks_ship_only_where_one_is_drawn(self):
        for url in ["/", "/notes/", *(f"/{slug}/" for slug in NOTES)]:
            self.assertIn('class="mark-sprite"', garden.page(url), url)
        self.assertNotIn('class="mark-sprite"', garden.page("/404.html"))

    def test_callout_icons_ship_only_with_callouts(self):
        self.assertIn('class="callout-sprite"', garden.page("/on-gates/"))
        self.assertNotIn('class="callout-sprite"', garden.page("/"))


class Prose(Case):
    def test_callouts(self):
        page = garden.page("/on-gates/")
        self.assertNotIn("[!", page, "a callout marker is visible text")
        for text in [
            'class="callout callout-warning"',
            "Watch the gate",
            "MARKER-CALLOUT-BODY",
            '<details class="callout callout-note">',
            '<details class="callout callout-tip" open>',
            ">Tip</summary>",
            # A type Hugo has never heard of.
            'class="callout callout-question"',
            "A type with no GitHub equivalent",
            'class="callout callout-important"',
            "MARKER-CALLOUT-IMPORTANT",
            'class="callout callout-example"',
            "MARKER-CALLOUT-EXAMPLE",
            'stroke="currentColor"',
        ]:
            self.assertIn(text, page)
        for icon in ["pencil", "flame", "alert-triangle", "help-circle", "list"]:
            self.assertIn(f'href="#callout-icon-{icon}"', page)

    def test_highlight_and_code(self):
        page = garden.page("/on-gates/")
        self.assertIn("<mark>MARKER-HIGHLIGHT</mark>", page)
        self.assertIn("MARKER-IN-CODE", page, "a comment in code was stripped")

    def test_maths(self):
        # KaTeX's stylesheet is linked only where an equation rendered.
        page = garden.page("/on-gates/")
        self.assertIn('class="katex"', page)
        self.assertIn("katex.min.css", page)
        self.assertNotIn("katex.min.css", garden.page("/"))
        self.assertTrue(garden.file("/katex/katex.min.css"))

    def test_two_prices_in_a_paragraph_do_not_break_the_build(self):
        # They parse as maths, and the dash between them was once fatal.
        page = garden.page("/on-money/")
        self.assertIn('class="katex"', page)
        self.assertIn("decade-old technology", page)

    def test_tables(self):
        page = garden.page("/on-gates/")
        self.has(r'<div class="table-container"[^>]*>\s*<table', page, "no wrapper")
        self.assertIn("MARKER-TABLE-CELL", page)
        # Column widths are the browser's to measure; both ways of setting
        # them by hand have shipped and were worse.
        self.assertNotIn("<colgroup", page)
        self.no_rule("table", r"table-layout:\s*fixed", "estimated widths bind")
        self.no_rule("table", r"width:\s*max-content", "nothing wraps")
        self.rule("table", r"width:\s*100%", "tables do not fill the measure")
        # `anywhere` lets a column shrink to one letter and still claim to fit.
        self.rule(r"\bth,\s*td", r"overflow-wrap:\s*break-word", "cells do not wrap")
        self.no_rule(r"\bth,\s*td", r"overflow-wrap:\s*anywhere", "letters stack")
        self.rule(r"\.table-container", r"\blocal\b", "no scroll shadow")
        self.rule(r"\.table-container", r"\bmargin:", "a table touches what follows")
        self.has(
            r"@media print\s*{.*\.table-container\s*{[^}]*overflow-x:\s*visible",
            css,
            "a wide table is clipped when printed",
        )


class Stylesheet(Case):
    """Settled choices that nothing else would notice drifting."""

    def test_fetches_nothing(self):
        self.lacks(r"fonts\.(googleapis|gstatic)\.com", css, "a font CDN")

    def test_reading_hue(self):
        self.has(r"--reading:\s*#4d699b", css, "light")
        self.has(r"--reading:\s*#e6c384", css, "dark")
        self.rule(r"\.rail a\.current", r"var\(--reading\)", "current section")
        self.rule(
            r"\.section-map-list a\.current \.section-map-fill",
            r"var\(--reading\)",
            "current section's bar",
        )

    def test_callout_hues(self):
        self.has(
            r"\.callout-important[^}]*light-dark\(#6f894e,\s?#98bb6c\)",
            css,
            "important has left the tip group's green",
        )
        self.rule(r"\.callout-example", r"light-dark\(#624c83,\s?#957fb8\)", "example")
        self.lacks(r"\.callout-important,\s*\.callout-example", css, "regrouped")
        self.rule(r"\.callout-icon", "width", "the callout icon has no size")

    def test_topic_hues(self):
        self.rule(r"\.mark", "width", "the mark has no size")
        self.rule(
            r"\.mark", r"color:\s*var\(--topic,\s*var\(--muted\)\)", "the mark's hue"
        )
        self.rule(r"a\.link-section", r"text-decoration-style:\s*dotted", "underline")
        # A missing slot is one grey shelf, months later, in the real vault.
        for slot in range(8):
            self.rule(rf"\.hue-{slot}", r"--topic:\s*light-dark\(", f"slot {slot}")
        # The two oldest shelves keep the colours they have always had.
        for slot, pair in [(4, r"#6f894e,\s?#98bb6c"), (2, r"#cc6d00,\s?#ff9e3b")]:
            self.rule(
                rf"\.hue-{slot}", rf"--topic:\s*light-dark\({pair}\)", f"slot {slot}"
            )
        self.lacks(
            r"--topic:\s*light-dark\(#77713f|--topic:[^;]*#e6c384",
            css,
            "a shelf is drawn in the trunk's yellow",
        )
        self.lacks(r"\.topic-[a-z-]+\s*{", css, "a shelf is coloured by name")


class Head(Case):
    def test_icon(self):
        icon = self.has(
            r'<link rel="icon"[^>]*href="([^"]+)"', garden.page("/"), "no icon"
        )
        self.assertTrue(garden.file(icon.group(1)), icon.group(1))

    def test_social_card(self):
        page = garden.page("/on-gates/")
        self.assertIn('<meta property="og:type" content="article"', page)
        self.assertIn(
            '<meta property="og:url" content="https://garden.test.invalid/on-gates/"',
            page,
        )
        self.has(
            rf'og:description" content="{re.escape(GATES_THESIS)}"', page, "thesis"
        )
        # The home page is where Hugo's own partial, which takes over silently
        # if ours is missing, would differ: it scrapes the body.
        head = garden.page("/").split("</head>")[0]
        self.assertIn('<meta property="og:type" content="website"', head)
        self.assertIn('og:description" content="A test garden."', head)
        self.assertNotIn("MARKER-INDEX-BODY", head)


class Feed(Case):
    def test_carries_whole_essays(self):
        # Parsed, because a stray byte before the declaration breaks readers.
        channel = ET.fromstring(garden.page("/index.xml")).find("channel")
        self.assertEqual(channel.findtext("description"), "A test garden.")
        self.assertNotIn("0001", channel.findtext("lastBuildDate") or "")
        items = {i.findtext("title"): i for i in channel.findall("item")}
        self.assertEqual(set(items), {title for title, _ in NOTES.values()})
        essay = items["On Gates"]
        self.assertEqual(essay.findtext("description"), GATES_THESIS)
        body = essay.findtext("{http://purl.org/rss/1.0/modules/content/}encoded")
        self.assertIn("MARKER-PUBLISHED-BODY", body or "")

    def test_sitemap(self):
        self.assertIn("/on-gates/", garden.page("/sitemap.xml"))


class Search(Case):
    @staticmethod
    def index():
        parts = []
        for path in (garden.site / "pagefind/fragment").iterdir():
            raw = path.read_bytes()
            parts.append(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        return b"\n".join(parts).decode()

    def test_loads_only_when_asked_for(self):
        page = garden.page("/on-gates/")
        self.lacks(r'<script[^>]*\bsrc="[^"]*pagefind', page, "loaded on every page")
        self.lacks(r'<link[^>]*\bhref="[^"]*pagefind', page, "loaded on every page")
        self.assertIn('data-js="/pagefind/pagefind-component-ui.js"', page)
        for kind in ["js", "css"]:
            self.assertTrue(garden.file(f"/pagefind/pagefind-component-ui.{kind}"))

    def test_covers_the_notes_and_only_their_own_words(self):
        index = self.index()
        for _, marker in NOTES.values():
            self.assertIn(marker, index)
        self.assertNotIn("Linked from", index, "backlinks are indexed")
        home = garden.page("/")
        body = home.index("data-pagefind-body")
        for outside in ['class="garden"', 'class="bonsai-notes"']:
            self.assertLess(home.index(outside), body, f"{outside} is indexed")


class Masthead(Case):
    def test_one_title_per_page(self):
        home = garden.page("/")
        self.assertIn('<h1 class="masthead-title">', home)
        self.assertEqual(home.count("masthead-title"), 1)
        self.lacks(r"<article[^>]*>\s*<h1", home, "the home page has a second title")
        essay = garden.page("/on-gates/")
        self.assertIn('<a class="masthead-title"', essay)
        self.assertNotIn('<h1 class="masthead-title">', essay)

    def test_links_match_the_configuration(self):
        for url in ["/", "/on-gates/"]:
            page = garden.page(url)
            for part in [
                r'<ul class="masthead-links">.*?</ul>',
                r"<footer.*?</footer>",
            ]:
                found = self.has(part, page, f"{url} has no link list").group(0)
                self.assertIn(
                    '<a href="https://github.com/example/test">GitHub</a>', found
                )
                # No URL yet: named, and not a link to nowhere.
                self.assertIn('<span class="link-placeholder">Resume</span>', found)
                self.assertNotIn('href=""', found)

    def test_drops_links_before_it_cuts_the_name(self):
        # Swept, because the failure lives in a few pixels between two steps.
        # The site's own list, so that adding a link that does not fit fails
        # here, and the longest list the steps were written for.
        # With their URLs, because an external link is wider by its arrow.
        github = {"GitHub": "https://github.com/example/test"}
        lists = [
            json.loads(os.environ["SITE_LINKS"]),
            {**github, "Projects": "/projects/", "Resume": "/resume/"},
        ]
        title, rows = browser.measure(
            "/",
            f"var lists = {json.dumps(lists)};" """
            var bar = document.querySelector(".masthead"), rows = [];
            var host = document.createElement("div");
            host.style.cssText = "position:absolute;left:-9999px;top:0";
            document.body.appendChild(host);
            for (var which = 0; which < lists.length; which++) {
              for (var width = 280; width <= 720; width++) {
                var box = document.createElement("div");
                box.style.width = width + "px";
                var clone = bar.cloneNode(true);
                clone.querySelector(".masthead-links").innerHTML =
                  Object.entries(lists[which]).map(function (link) {
                    return '<li><a href="' + link[1] + '">' + link[0] + "</a></li>";
                  }).join("");
                var items = clone.querySelectorAll(".masthead-links > li");
                box.appendChild(clone);
                host.appendChild(box);
                var title = clone.querySelector(".masthead-title");
                var shown = [].filter.call(items, function (li) {
                  return li.offsetParent !== null;
                }).map(function (li) { return li.textContent.trim(); });
                rows.push([which, width, shown,
                  title.scrollWidth - title.clientWidth,
                  clone.scrollWidth - clone.clientWidth]);
                box.remove();
              }
            }
            report([document.querySelector(".masthead-title").textContent.trim(), rows]);
            """,
        )
        self.assertEqual(title, os.environ["SITE_TITLE"])
        shown_at = {(which, width): shown for which, width, shown, _, _ in rows}
        self.assertEqual(
            [r for r in rows if r[2] and r[3] > 0][:5], [], "the name is cut first"
        )
        self.assertEqual([r for r in rows if r[4] > 0][:5], [], "the bar overflows")
        for which, names in enumerate(map(list, lists)):
            self.assertEqual(shown_at[which, 720], names)
            self.assertEqual(shown_at[which, 280], [])
            # A 360px phone less the page's padding.
            self.assertEqual(shown_at[which, 312], names[-1:])


class HomePage(Case):
    def test_tree_is_only_here(self):
        for stray in ['class="garden"', 'class="colophon"', 'class="bonsai-plate"']:
            self.assertIn(stray, garden.page("/"))
            self.assertNotIn(stray, garden.page("/on-gates/"))
        self.assertIsNone(garden.file("/bonsai.html"))
        self.assertIsNone(garden.file("/bonsai/"))

    def test_every_note_is_on_the_tree_once(self):
        home = garden.page("/")
        leaves = set(re.findall(r'<span class="leaf[^"]*" data-note="(\d+)"', home))
        captions = re.findall(r'<span data-note="(\d+)" data-url="([^"]+)"', home)
        self.assertEqual({n for n, _ in captions}, leaves)
        self.assertEqual(
            sorted(url for _, url in captions), sorted(f"/{slug}/" for slug in NOTES)
        )

    def drawing(self):
        home = garden.page("/")
        found = self.has(r'(<pre class="bonsai"[^>]*>)(.*?)</pre>', home, "no tree")
        return found.groups()

    def test_tree_states_its_own_width(self):
        # The stylesheet sizes the type from it, and has a default, so a wrong
        # number is a tree of the wrong size and no error.
        opening, drawn = self.drawing()
        self.assertIn('aria-hidden="true"', opening)
        columns = self.has(r"--cols:\s*(\d+)", opening, "no --cols").group(1)
        lines = html.unescape(re.sub(r"<[^>]+>", "", drawn)).split("\n")
        self.assertEqual(int(columns), max(map(len, lines)))

    def test_tree_grows_out_of_its_pot(self):
        _, drawn = self.drawing()
        grew = {"pot": [], "wood": [], "leaf": []}
        times = []
        for kind, time in re.findall(
            r'<span class="([^"]*)"[^>]*data-grow="(\d+)"', drawn
        ):
            kind = kind.split()[0]
            times.append(int(time))
            grew.setdefault("pot" if kind == "soil" else kind, []).append(int(time))
        self.assertEqual((min(times), max(times)), (0, 1000))
        pot, wood, leaf = grew["pot"], grew["wood"], grew["leaf"]
        self.assertTrue(min(pot) <= min(wood) < min(leaf), "order of appearing")
        self.assertTrue(max(pot) < max(wood) < max(leaf), "order of finishing")

    def test_colophon_counts_the_published_notes(self):
        stages = [garden.front(slug)["maturity"] for slug in NOTES]
        line = self.has(
            r'<p class="colophon">(.*?)</p>', garden.page("/"), "no colophon"
        ).group(1)
        counted = self.has(
            r"(\d+) notes? &middot;\s*(\d+) evergreen &middot;\s*"
            r"(\d+) growing &middot;\s*(\d+) seedlings?",
            line,
            "the colophon is not a count",
        )
        self.assertEqual(
            [int(n) for n in counted.groups()],
            [len(stages)]
            + [stages.count(s) for s in ("evergreen", "sapling", "seedling")],
        )
        self.assertIn("evergreen", stages)

    def test_header_and_tree_share_the_prose_column(self):
        header, article, layout, tree = browser.measure(
            "/",
            """
            report([".masthead", ".layout > article", ".layout", ".garden"].map(
              function (selector) {
                var box = document.querySelector(selector).getBoundingClientRect();
                return [box.left, box.right];
              }));
            """,
        )
        for name, box in [("header", header), ("tree", tree)]:
            self.assertAlmostEqual(box[0], article[0], delta=1, msg=name)
            self.assertAlmostEqual(box[1], article[1], delta=1, msg=name)
        self.assertGreater(layout[1] - article[1], 100, "not the wide layout")


class Margin(Case):
    def test_facts_are_on_every_note(self):
        for slug in NOTES:
            page = garden.page(f"/{slug}/")
            self.has(r'<aside class="rail(?: rail-wide-only)?">', page, slug)
            for label in ["Published", "Reading time", "Maturity"]:
                self.assertIn(f"<dt>{label}</dt>", page, slug)
        page = garden.page("/on-money/")
        self.assertIn("<dd>1 min</dd>", page)
        self.assertIn('href="#mark-evergreen"', page)
        self.assertIn('<dd class="topic-lighting hue-2">', page)

    def test_dateline_repeats_the_facts(self):
        line = self.has(
            r'<p class="dateline">(.*?)</p>', garden.page("/on-sections/"), "none"
        ).group(1)
        self.assertIn("min read", line)
        self.assertIn('href="#mark-', line)

    def test_facts_show_once_at_either_width(self):
        probe = """
            report([".layout > article > .dateline", ".margin-facts", ".rail"].map(
              function (selector) {
                var element = document.querySelector(selector);
                return element.getClientRects().length > 0;
              }));
            """
        # on-gates is cited by nothing, so when narrow its margin is empty and
        # must not leave a rule across the page. on-money's holds backlinks.
        for slug, window, expected in [
            ("on-gates", "1600,1200", [False, True, True]),
            ("on-gates", "600,1200", [True, False, False]),
            ("on-money", "600,1200", [True, False, True]),
        ]:
            with self.subTest(slug, window=window):
                self.assertEqual(
                    browser.measure(f"/{slug}/", probe, window),
                    expected,
                    "visible: dateline, margin facts, margin",
                )


class SectionMap(Case):
    def test_entries(self):
        page = garden.page("/on-sections/")
        widest = self.has(
            r'class="section-map-list" style="--widest: (\d+)"', page, "no map"
        )
        rows = re.findall(
            r'<a href="#([^"]+)" style="--w: (\d+)">\s*'
            r'<span class="section-map-name">([^<]+)</span>',
            page,
        )
        self.assertEqual(len(rows), 4)
        weights = [int(weight) for _, weight, _ in rows]
        self.assertEqual(int(widest.group(1)), max(weights))
        self.assertEqual(len(set(weights)), 4)
        for fragment, _, name in rows:
            self.assertIn(f'id="{fragment}"', page)
            self.assertTrue(name.strip())

    def test_only_with_enough_sections(self):
        for slug in ["on-gates", "on-money"]:
            self.assertNotIn(
                '<nav class="rail-nav section-map"', garden.page(f"/{slug}/")
            )

    def test_is_to_scale_with_its_names_showing(self):
        track, rows = browser.measure(
            "/on-sections/",
            """
            var rows = [].map.call(
              document.querySelectorAll(".section-map-list a"), function (a) {
                var name = a.querySelector(".section-map-name");
                var style = getComputedStyle(name);
                return {
                  words: Number(a.style.getPropertyValue("--w")),
                  bar: a.querySelector(".section-map-bar").getBoundingClientRect().width,
                  height: name.getBoundingClientRect().height,
                  opacity: style.opacity, visibility: style.visibility
                };
              });
            report([document.querySelector(".section-map-list")
              .getBoundingClientRect().width, rows]);
            """,
        )
        self.assertGreater(track, 100, "the map is not in the margin")
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertGreaterEqual(row["height"], 10, row)
            self.assertEqual((row["opacity"], row["visibility"]), ("1", "visible"))
            self.assertGreaterEqual(row["bar"], 8, row)
        longest = max(rows, key=lambda row: row["words"])
        self.assertAlmostEqual(longest["bar"], track, delta=2)
        # Bars at the minimum width are that wide on purpose.
        ratios = [row["bar"] / row["words"] for row in rows if row["bar"] > 10]
        self.assertGreaterEqual(len(ratios), 3)
        self.assertLess(max(ratios) / min(ratios), 1.2, rows)

    def test_reading_line_sweeps_every_section(self):
        # Scroll events are dispatched by hand: headless Chromium moves the
        # page but does not deliver them. The window is short so it scrolls.
        sweep = browser.measure(
            "/on-sections/",
            """
            window.addEventListener("load", function () {
              var limit = document.documentElement.scrollHeight - innerHeight;
              var links = [].slice.call(
                document.querySelectorAll(".section-map-list a"));
              var tops = links.map(function (a) {
                return document.getElementById(decodeURIComponent(a.hash.slice(1)))
                  .getBoundingClientRect().top;
              });
              var end = document.querySelector("article")
                .getBoundingClientRect().bottom;
              var samples = [];
              for (var s = 0; s <= 200; s++) {
                var y = Math.round((limit * s) / 200);
                scrollTo(0, y);
                dispatchEvent(new Event("scroll"));
                samples.push([y,
                  links.findIndex(function (a) {
                    return a.classList.contains("current");
                  }),
                  links.map(function (a) {
                    return parseFloat(a.style.getPropertyValue("--fill") || "0");
                  })]);
              }
              report({limit: limit, tops: tops, end: end, samples: samples});
            });
            """,
            "1600,480",
        )
        samples, tops = sweep["samples"], sweep["tops"]
        self.assertGreater(sweep["limit"], 200, "the page does not scroll")
        currents = [current for _, current, _ in samples]
        self.assertEqual(set(currents) - {-1}, {0, 1, 2, 3}, "a section is skipped")
        self.assertEqual(currents, sorted(currents), "the mark went backwards")
        self.assertEqual(currents[-1], 3)
        self.assertTrue(all(fill >= 0.999 for fill in samples[-1][2]), samples[-1])
        # A bar is full when the next section takes over, to within the
        # sweep's own resolution.
        step = samples[1][0] - samples[0][0]
        ends = [*tops[1:], sweep["end"]]
        for (_, before, fills), (_, after, _) in zip(samples, samples[1:]):
            if after > before >= 0:
                left = (1 - fills[before]) * (ends[before] - tops[before])
                self.assertLessEqual(left, 2 * step, f"section {before} jumped")


class Sidenotes(Case):
    def test_each_sits_by_its_citation(self):
        # on-sidenotes.md cites a tall note, then another a line later, then
        # one far below. They share one column, so the second must clear the
        # first, and the third must sit exactly on its own line.
        measured = browser.measure(
            "/on-sidenotes/",
            """
            var tries = 0;
            (function wait() {
              var notes = [].slice.call(document.querySelectorAll(".sidenote"));
              var placed = notes.length && document.readyState === "complete" &&
                notes.every(function (n) { return n.style.top !== ""; });
              if (!placed && ++tries < 200) return void setTimeout(wait, 50);
              // A beat longer, for the placement that fonts and load trigger.
              setTimeout(function () {
                report({
                  cites: [].map.call(
                    document.querySelectorAll("a.footnote-ref"), function (a) {
                      return [a.hash.slice(1), a.getBoundingClientRect().top];
                    }),
                  notes: notes.map(function (n) {
                    var box = n.getBoundingClientRect();
                    return [n.id, n.style.top !== "", box.top, box.bottom];
                  })
                });
              }, 500);
            })();
            """,
        )
        cites = dict(measured["cites"])
        notes = {name: (top, end) for name, ok, top, end in measured["notes"] if ok}
        self.assertEqual(list(cites), ["fn:1", "fn:2", "fn:3"])
        self.assertEqual(set(notes), set(cites), "a note was never placed")
        above = None
        for name, cite in sorted(cites.items(), key=lambda item: item[1]):
            top, end = notes[name]
            self.assertGreaterEqual(top, cite - 3, f"{name} is above its citation")
            if above is not None:
                self.assertGreaterEqual(top, above - 1, f"{name} overlaps")
            floor = max(cite, above or cite)
            self.assertLessEqual(top, floor + 16, f"{name} was pushed too far")
            above = end
        self.assertGreater(notes["fn:2"][0], cites["fn:2"] + 3, "nothing to clear")
        self.assertAlmostEqual(notes["fn:3"][0], cites["fn:3"], delta=3)


class NotFound(Case):
    def test_life_is_on_the_404_alone(self):
        self.has(
            r'</p>\s*<aside class="life" aria-hidden="true">',
            garden.page("/404.html"),
            "the life is not under the message",
        )
        for url in ["/", "/on-gates/"]:
            self.assertNotIn("garden-life", garden.page(url))

    def test_life_runs_only_when_seen_and_wanted(self):
        running = browser.dom("/no-such-note")
        self.assertIn('data-running="true"', running)
        population = self.has(r'data-population="(\d+)"', running, "no population")
        self.assertGreater(int(population.group(1)), 5, "it never left its seed")
        for why, window, flags in [
            ("reduced motion", "1600,1200", ["--force-prefers-reduced-motion"]),
            ("out of view", "400,50", []),
        ]:
            with self.subTest(why):
                dom = browser.dom("/no-such-note", window, *flags)
                self.assertIn('id="garden-life"', dom)
                self.assertNotIn('data-running="true"', dom)


if __name__ == "__main__":
    unittest.main(verbosity=2)
