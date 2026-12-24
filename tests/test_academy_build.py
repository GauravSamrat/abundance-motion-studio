"""Tests for the A1 Academy publishing pipeline (scripts/academy_build.py).

Stdlib only. Positive tests run against the real repo (`academy/` -> `docs/academy/`
+ `academy/dist/`); negative tests run against a disposable fixture copy so the
canonical content is never touched.
"""
import contextlib
import csv
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import academy_build as ab  # noqa: E402

WEB = ROOT / "academy" / "dist" / "web"
DOCS = ROOT / "docs" / "academy"
BASE = ab.DEFAULT_BASE_URL
WEB_PREFIX = ab.WEB_PREFIX
VOID_TAGS = {"meta", "link", "br", "hr", "input", "img", "source", "area", "base", "col", "embed", "param", "track", "wbr"}

_CACHE = {}


def canonical():
    if "canon" not in _CACHE:
        _CACHE["canon"] = ab.load_canonical(ROOT)
    return _CACHE["canon"]


def built_files():
    if "files" not in _CACHE:
        _CACHE["files"] = ab.build_outputs(canonical(), BASE)
    return _CACHE["files"]


def read_rel(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.hrefs = []
        self.tags = []
        self.h1 = 0
        self.jsonld = []
        self.scripts = []
        self._in_ld = False
        self._ld_buf = []
        self._in_script = False
        self._script_attrs = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "a" and "href" in a:
            self.hrefs.append(a["href"])
        if tag == "h1":
            self.h1 += 1
        if tag == "script":
            self._in_script = True
            self._script_attrs = a
            if a.get("type") == "application/ld+json":
                self._in_ld = True
                self._ld_buf = []
            else:
                self.scripts.append(a)

    def handle_endtag(self, tag):
        if tag == "script":
            if self._in_ld:
                self.jsonld.append("".join(self._ld_buf))
                self._in_ld = False
            self._in_script = False

    def handle_data(self, data):
        if self._in_ld:
            self._ld_buf.append(data)


def parse_page(text):
    p = PageParser()
    p.feed(text)
    return p


def md_links_outside_code(text):
    """Yield (href, line, in_fence) for inline Markdown links in generated docs."""
    in_fence = False
    for line in text.split("\n"):
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for m in re.finditer(r"\]\(([^)\s]+)\)", line):
            yield m.group(1), line


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def replace_once(path, old, new):
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"test fixture: {old!r} not found in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


class CanonicalAndCliTests(unittest.TestCase):
    def test_canonical_counts_and_order(self):
        canon = canonical()
        self.assertEqual(
            [it.id for it in canon.items],
            [
                "path-foundations-01",
                "1.1",
                "2.2",
                "tut-move-a-character-in-studio",
                "tut-pose-a-cutout-character",
                "project-character-walk",
                "science-light-colour-vision",
            ],
        )
        self.assertEqual(
            [len(canon.of_type(t)) for t in ab.TYPES],
            [1, 2, 2, 1, 1],
        )
        self.assertEqual(len(canon.glossary["terms"]), 31)
        self.assertEqual(len(canon.json_index["properties"]), 87)
        self.assertEqual(canon.examples, ["academy/examples/character-walk.json"])
        self.assertTrue(canon.items[0].url.startswith("/academy/"))

    def test_examples_pass_engine_validate(self):
        examples = sorted((ROOT / "academy" / "examples").glob("*.json"))
        self.assertTrue(examples)
        for example in examples:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(ROOT / "src" / "engine.py"), "validate", str(example)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertIn("Project valid", proc.stdout)
            payload = json.loads(proc.stdout[proc.stdout.index("{"):])
            self.assertIs(payload["valid"], True)
            self.assertGreater(payload["frames"], 0)

    def test_build_is_deterministic_utf8_lf_no_images(self):
        first = built_files()
        second = ab.build_outputs(ab.load_canonical(ROOT), BASE)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 51)
        for rel, data in first.items():
            raw = data if isinstance(data, bytes) else data.encode("utf-8")
            if rel.endswith(".mp4"):
                self.assertIsInstance(data, bytes, f"{rel}: mp4 must be bytes")
                continue
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"{rel}: unexpected BOM")
            self.assertNotIn(b"\r\n", raw, f"{rel}: CRLF in generated output")
            if isinstance(data, str):
                self.assertNotIn("\r", data, f"{rel}: CR in generated text")
            self.assertNotRegex(rel.lower(), r"\.(png|jpe?g|gif|webp|svg|ico|woff2?)$", f"{rel}: image/font target")

    def test_targets_on_disk_match_generator(self):
        files = built_files()
        self.assertEqual(ab.compare_targets(ROOT, files), [])
        on_disk = set()
        for base in (DOCS, ROOT / "academy" / "dist"):
            for fp in base.rglob("*"):
                if fp.is_file():
                    on_disk.add(fp.relative_to(ROOT).as_posix())
        self.assertEqual(on_disk, set(files))
        # Old A0 pilot markdown files and any extra files are gone: exact set matches.
        self.assertEqual(len([p for p in DOCS.iterdir() if p.is_file()]), 5)

    def test_cli_validate_and_check_on_repo(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = ab.main(["--validate"])
        self.assertEqual(rc, 0, err.getvalue())
        self.assertIn("Academy OK: 7 items", out.getvalue())
        self.assertIn("31 glossary terms", out.getvalue())
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = ab.main(["--check"])
        self.assertEqual(rc, 0, err.getvalue())
        self.assertIn("Academy check OK", out.getvalue())
        self.assertIn("51 generated files", out.getvalue())

    def test_base_url_normalisation(self):
        self.assertEqual(ab.normalize_base_url("https://example.test/"), "https://example.test")
        self.assertEqual(ab.normalize_base_url(" https://example.test/studio/ "), "https://example.test/studio")
        self.assertEqual(ab.normalize_base_url("http://127.0.0.1:8770"), "http://127.0.0.1:8770")
        for bad in ("", "ftp://example.test", "https://example.test?x=1", "https://example.test/a b", "example.test"):
            with self.assertRaises(ab.AcademyError):
                ab.normalize_base_url(bad)


class WebContractTests(unittest.TestCase):
    def test_pages_json_contract(self):
        pages = json.loads(read_rel("academy/dist/web/pages.json"))
        expected_keys = {
            "id", "slug", "type", "title", "level", "track", "status", "minutes", "url",
            "seo_title", "seo_description", "prereqs", "downloads", "updated",
        }
        self.assertEqual(len(pages), 7)
        for page in pages:
            self.assertEqual(set(page), expected_keys)
            self.assertTrue(page["url"].startswith("/academy/"))
            self.assertLessEqual(len(page["seo_title"]), 60)
            self.assertLessEqual(len(page["seo_description"]), 155)
            self.assertRegex(page["updated"], r"^\d{4}-\d{2}-\d{2}$")
            for dl in page["downloads"]:
                self.assertTrue(dl.startswith("/academy/downloads/"))
                self.assertTrue((WEB / dl[len("/academy/"):]).is_file(), dl)
        by_id = {p["id"]: p for p in pages}
        self.assertEqual([p["id"] for p in pages][:3], ["path-foundations-01", "1.1", "2.2"])
        self.assertEqual(by_id["path-foundations-01"]["prereqs"], [])
        self.assertEqual(by_id["1.1"]["prereqs"], [])
        self.assertEqual(by_id["2.2"]["prereqs"], ["1.1"])
        self.assertEqual(by_id["tut-move-a-character-in-studio"]["prereqs"], ["1.1"])
        self.assertEqual(by_id["project-character-walk"]["prereqs"], ["1.1", "2.2"])
        self.assertEqual(by_id["science-light-colour-vision"]["prereqs"], ["1.1"])
        self.assertEqual(
            by_id["tut-move-a-character-in-studio"]["downloads"],
            ["/academy/downloads/examples/character-walk.json"],
        )
        self.assertEqual(by_id["1.1"]["track"], "01-digital-foundations")
        self.assertEqual(by_id["science-light-colour-vision"]["track"], "cross-track")
        self.assertEqual(by_id["path-foundations-01"]["status"], "partial")

    def test_search_index_contract(self):
        rows = json.loads(read_rel("academy/dist/web/search-index.json"))
        self.assertEqual(len(rows), 7)
        pages = json.loads(read_rel("academy/dist/web/pages.json"))
        self.assertEqual([r["id"] for r in rows], [p["id"] for p in pages])
        for row, page in zip(rows, pages):
            self.assertEqual(set(row), {"id", "title", "url", "type", "level", "headings", "text"})
            self.assertEqual(row["url"], page["url"])
            self.assertIsInstance(row["headings"], list)
            self.assertTrue(row["headings"])
            self.assertNotIn("`", row["text"])
            self.assertNotIn("](", row["text"])
            self.assertNotIn("**Next:**", row["text"])
            self.assertNotIn("**Prereqs:**", row["text"])
            self.assertNotIn("\n#", row["text"])
            self.assertGreater(len(row["text"]), 500)
        lesson = rows[1]
        self.assertIn("Overview", lesson["headings"])
        self.assertIn("Science bridge", lesson["headings"])
        self.assertIn("keyframes", " ".join(lesson["headings"]).lower())
        self.assertNotIn("\n", lesson["text"])
        self.assertIn("linear", lesson["text"].lower())

    def test_sitemap_and_robots(self):
        sitemap = read_rel("academy/dist/web/sitemap.xml")
        self.assertTrue(sitemap.startswith('<?xml version="1.0" encoding="UTF-8"?>'))
        self.assertIn("<!-- DO NOT EDIT — generated from academy/content/ -->", sitemap)
        tree = ET.fromstring(sitemap)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = tree.findall("s:url", ns)
        locs = [u.find("s:loc", ns).text for u in urls]
        expected = [BASE + "/academy"] + [
            BASE + "/academy/" + p for p in (
                "paths/foundations-01", "lessons/coordinates-and-motion", "lessons/rigging-poses",
                "tutorials/move-a-character-in-studio", "tutorials/pose-a-cutout-character",
                "projects/character-walk", "science/light-colour-vision",
                "glossary", "json-reference", "search", "library",
            )
        ]
        self.assertEqual(locs, expected)
        lastmods = [u.find("s:lastmod", ns).text if u.find("s:lastmod", ns) is not None else None for u in urls]
        self.assertEqual(lastmods[:8], [None] + ["2026-12-23"] * 7)
        robots = read_rel("academy/dist/web/robots.txt")
        self.assertIn("User-agent: *", robots)
        self.assertIn("Allow: /academy", robots)
        self.assertIn(f"Sitemap: {BASE}/academy/sitemap.xml", robots)

    def test_web_html_shell_seo_jsonld_and_links(self):
        pages = json.loads(read_rel("academy/dist/web/pages.json"))
        by_url = {p["url"]: p for p in pages}
        html_files = sorted(WEB.rglob("*.html"))
        self.assertEqual(len(html_files), 12)
        for fp in html_files:
            rel = fp.relative_to(WEB).as_posix()
            text = fp.read_text(encoding="utf-8")
            with self.subTest(page=rel):
                route = rel.replace("index.html", "").strip("/")
                self.assertTrue(text.startswith("<!DOCTYPE html>\n<!-- DO NOT EDIT — generated from academy/content/ -->\n"))
                self.assertIn('<html lang="hi-Latn">', text)
                self.assertIn('<meta name="viewport" content="width=device-width, initial-scale=1">', text)
                self.assertIn('<meta name="theme-color" content="#141110">', text)
                is_video_page = route == "tutorials/move-a-character-in-studio"
                # A4: only the recorded tutorial page may reference media sources; strip those
                # two tags before running the strict no-src / no-image checks below.
                scan = text
                if is_video_page:
                    media_tags = re.findall(
                        r'<(?:source|track)\b[^>]*\bsrc="/academy/media/tutorials/move-a-character-in-studio/'
                        r'(?:tutorial\.mp4|captions-hi\.vtt)"[^>]*>',
                        text,
                    )
                    self.assertEqual(len(media_tags), 2, media_tags)
                    scan = re.sub(
                        r'<(?:source|track)\b[^>]*\bsrc="/academy/media/tutorials/move-a-character-in-studio/'
                        r'(?:tutorial\.mp4|captions-hi\.vtt)"[^>]*>',
                        "",
                        text,
                    )
                else:
                    self.assertNotIn("tutorial.mp4", text)
                self.assertNotIn("<img", scan)
                self.assertNotIn("data:image", scan)
                self.assertNotIn("src=", scan)
                self.assertNotIn("srcset=", scan)
                self.assertNotIn("<picture", scan)
                self.assertNotIn("background-image", scan)
                self.assertNotIn("url(", scan)
                self.assertNotIn("rel=\"stylesheet\"", scan)
                self.assertNotIn("fonts.googleapis", scan)
                p = parse_page(text)
                self.assertEqual(p.h1, 1, "exactly one h1")
                self.assertEqual(len(p.ids), len(set(p.ids)), "duplicate ids")
                ids = set(p.ids)
                # JSON-LD
                self.assertTrue(p.jsonld)
                objs = [json.loads(x) for x in p.jsonld]
                types = [o.get("@type") for o in objs if isinstance(o, dict)]
                self.assertIn("BreadcrumbList", types)
                # Canonical + meta
                expected_url = BASE + "/academy" + (("/" + route) if route else "")
                m = re.search(r'<link rel="canonical" href="([^"]+)">', text)
                self.assertIsNotNone(m)
                self.assertEqual(m.group(1), expected_url)
                self.assertIn(f'<meta property="og:url" content="{expected_url}">', text)
                self.assertIn('<meta property="og:site_name" content="AMS Academy">', text)
                self.assertIn('<meta name="twitter:card" content="summary">', text)
                self.assertIn('<meta property="og:locale" content="hi_IN">', text)
                self.assertIn(f'<meta property="og:type" content="{"article" if "/" in route and route.split("/")[0] in ("paths", "lessons", "tutorials", "projects", "science") else "website"}">', text)
                # Description present and within SEO limit
                dm = re.search(r'<meta name="description" content="([^"]*)">', text)
                self.assertIsNotNone(dm)
                self.assertTrue(dm.group(1))
                tm = re.search(r"<title>([^<]+)</title>", text)
                self.assertIsNotNone(tm)
                if route in by_url:
                    page = by_url["/" + route]
                    self.assertEqual(tm.group(1).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"), page["seo_title"])
                    self.assertLessEqual(len(page["seo_title"]), 60)
                    self.assertLessEqual(len(page["seo_description"]), 155)
                    if page["type"] == "path":
                        self.assertIn("Course", types)
                    else:
                        self.assertIn("LearningResource", types)
                # Scripts: JSON-LD + inline search script + shared inline A3 app script (no src).
                app_scripts = 0
                for a in p.scripts:
                    if a.get("type") == "application/ld+json":
                        self.assertNotIn("src", a)
                    elif route == "search":
                        self.assertNotIn("src", a)
                        if a.get("data-ams-app") == "academy":
                            app_scripts += 1
                    elif a.get("data-ams-app") == "academy":
                        self.assertNotIn("src", a)
                        app_scripts += 1
                    else:
                        self.fail(f"unexpected script on {rel}: {a}")
                self.assertEqual(app_scripts, 1, f"{rel}: expected exactly one inline A3 app script")
                if route == "search":
                    self.assertIn("fetch('/academy/search-index.json')", text)
                self.assertNotIn("<script>", text)
                # Every internal link resolves inside the web bundle, and fragments exist.
                for href in p.hrefs:
                    if re.match(r"^(https?:|mailto:)", href):
                        continue
                    if href.startswith("#"):
                        self.assertIn(href[1:], ids)
                        continue
                    sp = urlsplit(href)
                    path = unquote(sp.path)
                    self.assertTrue(path.startswith("/academy"), href)
                    if path in ("/academy", "/academy/"):
                        target = WEB / "index.html"
                    else:
                        target = WEB / path[len("/academy/"):]
                        if target.is_dir():
                            target = target / "index.html"
                    self.assertTrue(target.is_file(), f"{rel}: broken link {href}")
                    if sp.fragment:
                        if target.suffix == ".html":
                            self.assertIn(f'id="{sp.fragment}"', target.read_text(encoding="utf-8"), href)

    def test_special_pages_content(self):
        # Home
        home = read_rel("academy/dist/web/index.html")
        self.assertIn("<strong>2</strong><span>Lessons</span>", home)
        self.assertIn("<strong>31</strong><span>Glossary terms</span>", home)
        for title in ("Learning paths", "Lessons", "Studio tutorials", "Creation projects", "Science bridges",
                      "Glossary", "JSON reference", "Search", "Library"):
            self.assertIn(title, home)
        for p in json.loads(read_rel("academy/dist/web/pages.json")):
            self.assertIn(f'href="{p["url"]}"', home)
        home_ld = [json.loads(x) for x in parse_page(home).jsonld]
        self.assertIn("WebSite", [o["@type"] for o in home_ld])
        site = next(o for o in home_ld if o["@type"] == "WebSite")
        self.assertEqual(site["url"], BASE + "/academy")
        self.assertEqual(site["potentialAction"]["target"], BASE + "/academy/search?q={search_term_string}")
        # Content pages have related + source note + markdown mirror; downloads where declared
        path_html = read_rel("academy/dist/web/paths/foundations-01/index.html")
        self.assertIn('<h2 id="related-title">Related</h2>', path_html)
        self.assertIn('href="/academy/glossary"', path_html)
        self.assertIn('href="/academy/paths/foundations-01/index.md"', path_html)
        project_html = read_rel("academy/dist/web/projects/character-walk/index.html")
        self.assertIn('href="/academy/downloads/examples/character-walk.json" download', project_html)
        self.assertIn("character-walk.json", project_html)
        self.assertIn("2,429 bytes", project_html)
        # Glossary page
        gloss = read_rel("academy/dist/web/glossary/index.html")
        self.assertEqual(gloss.count('class="term"'), 31)
        gp = parse_page(gloss)
        gl_ld = [json.loads(x) for x in gp.jsonld]
        self.assertIn("DefinedTermSet", [o["@type"] for o in gl_ld])
        termset = next(o for o in gl_ld if o["@type"] == "DefinedTermSet")
        self.assertEqual(len(termset["hasDefinedTerm"]), 31)
        for term in canonical().glossary["terms"]:
            self.assertIn(f'id="term-{term["slug"]}"', gloss)
        # JSON reference page
        jref = read_rel("academy/dist/web/json-reference/index.html")
        self.assertEqual(jref.count('class="prop"'), 87)
        jp = parse_page(jref)
        self.assertIn("TechArticle", [json.loads(x)["@type"] for x in jp.jsonld])
        self.assertIn('id="prop-element-keyframes"', jref)
        self.assertEqual(jref.count('class="legend"'), 1)
        # Library page
        lib = read_rel("academy/dist/web/library/index.html")
        self.assertIn("character-walk.json", lib)
        self.assertIn("CONTENT-SCHEMA.md", lib)
        self.assertIn('href="/academy/downloads/CONTENT-SCHEMA.md" download', lib)
        self.assertIn("1080×1920", lib)
        self.assertIn("120 frames", lib)
        self.assertEqual(lib.count('class="term"'), 2)
        self.assertIn("CollectionPage", [json.loads(x)["@type"] for x in parse_page(lib).jsonld])
        # Search page
        srch = read_rel("academy/dist/web/search/index.html")
        self.assertIn('id="academy-search-form"', srch)
        self.assertIn('id="q"', srch)
        self.assertIn("<noscript>", srch)
        self.assertIn("fetch('/academy/search-index.json')", srch)
        self.assertIn("All pages", srch)


def github_slug(text):
    out = text.strip().lower()
    out = re.sub(r"[^\w\s-]", "", out, flags=re.UNICODE)
    out = re.sub(r"\s+", "-", out)
    return out


class DocsHelpbookTests(unittest.TestCase):
    def test_docs_targets_and_exact_file_set(self):
        docs_files = {p.relative_to(ROOT).as_posix() for p in DOCS.rglob("*") if p.is_file()}
        expected = {rel for rel in built_files() if rel.startswith("docs/academy/")}
        self.assertEqual(docs_files, expected)
        self.assertEqual(len(docs_files), 13)
        for rel in (
            "docs/academy/README.md",
            "docs/academy/GLOSSARY.md",
            "docs/academy/JSON-INDEX.md",
            "docs/academy/CONTENT-SCHEMA.md",
            "docs/academy/offline.html",
            "docs/academy/examples/character-walk.json",
        ):
            self.assertIn(rel, docs_files)
        for it in canonical().items:
            self.assertIn(f"docs/academy/{it.doc_rel}", docs_files)
        # Old pilot pages (manually authored in A0) are fully replaced.
        for old in ("docs/academy/getting-started.md", "docs/academy/pixel-math.md", "docs/academy/README.txt"):
            self.assertNotIn(old, docs_files)

    def test_markdown_notices_and_links_resolve(self):
        canon = canonical()
        for md in sorted(DOCS.rglob("*.md")):
            rel = md.relative_to(DOCS).as_posix()
            text = md.read_text(encoding="utf-8")
            with self.subTest(doc=rel):
                self.assertTrue(text.startswith(ab.NOTICE + "\n\n"), rel)
                in_fence = False
                for line in text.split("\n"):
                    if line.startswith("```"):
                        in_fence = not in_fence
                        continue
                    if in_fence:
                        continue
                    for m in re.finditer(r"\]\(([^)\s]+)\)", line):
                        href = m.group(1)
                        if re.match(r"^https?://", href) or href.startswith("mailto:"):
                            continue
                        if href.startswith("#"):
                            frag = href[1:]
                            ok = f'id="{frag}"' in text or any(
                                github_slug(h) == frag for h in re.findall(r"^#+ (.+)$", text, re.M)
                            )
                            self.assertTrue(ok, f"missing md anchor {href} in {rel}")
                            continue
                        path, _, frag = href.partition("#")
                        target = (md.parent / unquote(path)).resolve()
                        self.assertTrue(str(target).startswith(str(DOCS.resolve())), f"escapes docs: {href}")
                        self.assertTrue(target.is_file(), f"broken link {href} in {rel}")
                        if frag and target.suffix == ".md":
                            ttext = target.read_text(encoding="utf-8")
                            ok = f'id="{frag}"' in ttext or any(
                                github_slug(h) == frag for h in re.findall(r"^#+ (.+)$", ttext, re.M)
                            )
                            self.assertTrue(ok, f"missing fragment {href} from {rel}")
        self.assertEqual(len(canon.items), 7)

    def test_docs_markdown_content_contract(self):
        readme = read_rel("docs/academy/README.md")
        self.assertIn("# AMS Academy — Offline Helpbook", readme)
        self.assertIn("python scripts/academy_build.py", readme)
        self.assertIn("offline.html", readme)
        self.assertIn("[Glossary](GLOSSARY.md)", readme)
        self.assertIn("[JSON reference](JSON-INDEX.md)", readme)
        self.assertIn("(paths/foundations-01.md)", readme)
        self.assertIn("31 terms", readme)
        self.assertIn("87 properties", readme)
        self.assertIn("academy/examples/character-walk.json", readme)
        self.assertIn("1.1", readme)
        self.assertIn("2.2", readme)
        for it in canonical().items:
            self.assertIn(f"[{it.title}]({it.doc_rel})", readme)
        gloss = read_rel("docs/academy/GLOSSARY.md")
        self.assertEqual(gloss.count("\n### "), 31)
        self.assertIn("**Jump to:** [A](#a)", gloss)
        self.assertIn("## A", gloss)
        self.assertIn("](lessons/coordinates-and-motion.md)", gloss)
        self.assertIn("](tutorials/move-a-character-in-studio.md)", gloss)
        self.assertNotIn("**", "\n".join(re.findall(r"^### (.+)$", gloss, re.M)))
        jidx = read_rel("docs/academy/JSON-INDEX.md")
        self.assertEqual(jidx.count("\n### `"), 87)
        self.assertIn("## Legend", jidx)
        self.assertEqual(len(re.findall(r'^<a id="group-[a-z0-9-]+"></a>$', jidx, re.M)), 10)
        self.assertIn("— 1 property", jidx)
        self.assertIn("— 21 properties", jidx)
        self.assertIn("](lessons/rigging-poses.md)", jidx)
        # Copied contract also carries the generated notice.
        schema = read_rel("docs/academy/CONTENT-SCHEMA.md")
        self.assertTrue(schema.startswith(ab.NOTICE + "\n\n# "))

    def test_content_docs_have_rewritten_relative_links(self):
        path_md = read_rel("docs/academy/paths/foundations-01.md")
        self.assertIn("](../lessons/coordinates-and-motion.md)", path_md)
        self.assertIn("](../tutorials/move-a-character-in-studio.md)", path_md)
        self.assertIn("](../examples/character-walk.json)", path_md)
        self.assertIn("](../GLOSSARY.md)", path_md)
        self.assertIn("](../JSON-INDEX.md)", path_md)
        self.assertIn("](../CONTENT-SCHEMA.md)", path_md)
        self.assertNotIn("../../content/", path_md)
        tutorial_md = read_rel("docs/academy/tutorials/move-a-character-in-studio.md")
        self.assertIn("](../lessons/coordinates-and-motion.md)", tutorial_md)
        self.assertIn("](../projects/character-walk.md)", tutorial_md)
        self.assertIn("](../examples/character-walk.json)", tutorial_md)
        self.assertNotIn("../../", tutorial_md)

    def test_offline_helpbook(self):
        text = read_rel("docs/academy/offline.html")
        self.assertTrue(text.startswith("<!DOCTYPE html>\n<!-- DO NOT EDIT — generated from academy/content/ -->\n"))
        self.assertIn('<html lang="hi-Latn">', text)
        self.assertIn('<meta name="robots" content="noindex">', text)
        self.assertNotIn('rel="canonical"', text)
        self.assertNotIn("<script", text.lower())
        self.assertNotIn("<img", text)
        self.assertNotIn("data:image", text)
        self.assertNotIn("src=", text)
        self.assertNotIn("url(", text)
        self.assertNotIn('rel="stylesheet"', text)
        p = parse_page(text)
        self.assertEqual(p.h1, 1)
        ids = set(p.ids)
        self.assertEqual(len(p.ids), len(ids), "duplicate ids in offline helpbook")
        self.assertIn("top", ids)
        self.assertIn("main", ids)
        self.assertEqual(text.count('class="page"'), 10)
        for it in canonical().items:
            self.assertIn(f"page-{it.plural}-{it.slug}", ids)
            self.assertIn(f'href="#page-{it.plural}-{it.slug}"', text)
            self.assertIn(it.doc_rel, text)
        for anchor in ("home", "paths", "lessons", "tutorials", "projects", "science", "glossary", "json-reference", "library"):
            self.assertIn(anchor, ids)
            self.assertIn(f'href="#{anchor}"', text)
        for term in canonical().glossary["terms"]:
            self.assertIn(f"glossary-{term['slug']}", ids)
            self.assertIn(term["term"], text)
        self.assertEqual(sum(1 for i in p.ids if i.startswith("json-prop-") and i != "json-prop-top"), 87)
        self.assertEqual(sum(1 for i in p.ids if i.startswith("glossary-") and i != "glossary-top"), 31)
        # All links: external, existing #anchor, or existing relative docs file (+ fragment).
        for href in p.hrefs:
            if re.match(r"^(https?:|mailto:)", href):
                continue
            if href.startswith("#"):
                self.assertIn(href[1:], ids, href)
                continue
            path, _, frag = href.partition("#")
            target = (DOCS / unquote(path)).resolve()
            self.assertTrue(str(target).startswith(str(DOCS.resolve())), href)
            self.assertTrue(target.is_file(), f"offline broken relative link {href}")
            if frag and target.suffix == ".html":
                self.assertIn(f'id="{frag}"', target.read_text(encoding="utf-8"), href)
        # Body section content from canonical docs is embedded (spot checks).
        self.assertIn("Prerequisite graph", text)
        self.assertIn("Motion ka math: keyframes", text)
        self.assertIn("Light aur visible spectrum", text)
        self.assertIn("Luminance, luma aur contrast", text)
        self.assertIn("character-walk.json", text)


class TutorialDerivativeTests(unittest.TestCase):
    def test_all_derivative_files_and_notices(self):
        canon = canonical()
        for it in canon.of_type("tutorial"):
            files = [
                f"academy/dist/scripts/{it.slug}.md",
                f"academy/dist/video/{it.slug}.md",
                f"academy/dist/video/{it.slug}.shots.csv",
                f"academy/dist/exercises/{it.slug}.md",
            ]
            for rel in files:
                self.assertTrue((ROOT / rel).is_file(), rel)
            for rel in (files[0], files[1], files[3]):
                text = read_rel(rel)
                self.assertTrue(text.startswith(ab.NOTICE + "\n\n"), rel)
                self.assertNotIn("\r", text)

    def test_shots_csv_rows(self):
        canon = canonical()
        expected_times = {
            "move-a-character-in-studio": ["0:00–0:15", "0:15–0:40", "0:40–1:05", "1:05–1:35", "1:35–2:10", "2:10–2:35", "2:35–3:00"],
            "pose-a-cutout-character": None,
        }
        for it in canon.of_type("tutorial"):
            rel = f"academy/dist/video/{it.slug}.shots.csv"
            raw = (ROOT / rel).read_bytes()
            self.assertNotIn(b"\r", raw)
            self.assertTrue(raw.endswith(b"\n"))
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            self.assertEqual(rows[0], ["Shot", "Time", "Panel", "Action", "Expected visual", "Caption"])
            self.assertEqual(len(rows), 8, rel)
            for idx, row in enumerate(rows[1:], start=1):
                self.assertEqual(len(row), 6, f"{rel}: row {idx}")
                self.assertEqual(row[0], str(idx))
                for cell in row:
                    self.assertTrue(cell.strip(), f"{rel}: row {idx} empty cell")
                    self.assertNotIn("`", cell)
                    self.assertNotIn("**", cell)
            if expected_times[it.slug]:
                self.assertEqual([r[1] for r in rows[1:]], expected_times[it.slug])
            self.assertEqual(rows[1][2], "Title / final clip")
            self.assertEqual(rows[1][5].strip('"').lower(), it.title.split(":")[0].lower())
        move = list(csv.reader(io.StringIO(read_rel("academy/dist/video/move-a-character-in-studio.shots.csv"))))
        self.assertEqual(move[3][:4], ["3", "0:40–1:05", "Scenes + Inspector", "Click walk, select element 4"])
        self.assertEqual(move[3][5], '"Select rig element"')
        self.assertIn("http://127.0.0.1:8770", move[2][4])

    def test_script_video_and_exercise_sections(self):
        canon = canonical()
        for it in canon.of_type("tutorial"):
            script = read_rel(f"academy/dist/scripts/{it.slug}.md")
            video = read_rel(f"academy/dist/video/{it.slug}.md")
            ex = read_rel(f"academy/dist/exercises/{it.slug}.md")
            with self.subTest(tutorial=it.slug):
                self.assertIn(f"# Narration script — {it.title}", script)
                self.assertIn("## Narration script", script)
                self.assertIn("## Step cues (tutorial walkthrough)", script)
                self.assertIn("## Recording plan", script)
                self.assertIn("## Tools, assets & downloads", script)
                expected_status = (
                    "**Video status:** ✅ recorded" if it.fm["video_status"] == "recorded"
                    else "**Video status:** ⬜ planned"
                )
                self.assertIn(expected_status, script)
                self.assertIn(f"**Lesson:** [{canon.by_id[it.fm['lesson']].id} — ", script)
                self.assertIn("**Project:** [Character Walk Across Frame — Creation Project](/academy/projects/character-walk)", script)
                self.assertIn("| Time | On-screen | Narration (Hinglish) |", script)
                script_rows = [ln for ln in script.split("\n") if ln.startswith("| ") and "---" not in ln]
                self.assertEqual(len(script_rows) - 1, 7)  # header + 7 narration rows
                self.assertIn("[character-walk.json](/academy/downloads/examples/character-walk.json)", script)
                self.assertIn(f"../video/{it.slug}.md", script)
                self.assertIn(f"../video/{it.slug}.shots.csv", script)
                self.assertIn(f"../exercises/{it.slug}.md", script)
                # Video outline
                self.assertIn(f"# Video outline — {it.title}", video)
                for heading in ("## Narration script", "## Screen-recording plan", "## Shot list"):
                    self.assertIn(heading, video)
                self.assertIn("| Shot | Time | Panel | Action | Expected visual | Caption |", video)
                self.assertIn(f"../scripts/{it.slug}.md", video)
                self.assertIn(f"{it.slug}.shots.csv", video)
                # Exercise sheet
                self.assertIn(f"# Practice sheet — {it.title}", ex)
                for heading in ("## Challenge", "## Success criteria", "## Bonus", "## Expected output",
                                "## Starter project & downloads"):
                    self.assertIn(heading, ex)
                self.assertNotIn("**Challenge:**", ex)
                self.assertNotIn("**Success criteria:**", ex)
                self.assertIn("**Generated by:** `scripts/academy_build.py`", ex)
                self.assertIn("[character-walk.json](/academy/downloads/examples/character-walk.json)", ex)
                self.assertIn("academy/examples/character-walk.json", ex)
                self.assertIn("`AMS Studio (scripts/studio_ui.py)`", ex)
        move_ex = read_rel("academy/dist/exercises/move-a-character-in-studio.md")
        self.assertIn("~3 min (180 s)", move_ex)
        self.assertIn("2.75 s → 650", move_ex)
        self.assertIn("`x` root", move_ex)
        self.assertIn("Expected: `Project valid` + `valid: true, scenes: 1, frames: 120, duration: 4.0, overlap_frames: 0, segments: 1`", move_ex)
        pose_ex = read_rel("academy/dist/exercises/pose-a-cutout-character.md")
        self.assertIn("~2.5 min (150 s)", pose_ex)
        self.assertIn("## Bonus", pose_ex)

    def test_derivative_markdown_links_resolve(self):
        dist = ROOT / "academy" / "dist"
        for md in sorted(dist.rglob("*.md")):
            rel = md.relative_to(dist).as_posix()
            text = md.read_text(encoding="utf-8")
            in_fence = False
            for line in text.split("\n"):
                if line.startswith("```"):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                for m in re.finditer(r"\]\(([^)\s]+)\)", line):
                    href = m.group(1)
                    if re.match(r"^(https?:|mailto:)", href):
                        continue
                    if href == "/academy" or href.startswith("/academy/") or href.startswith("/academy#") or href.startswith("/academy?"):
                        relp = href[len("/academy"):].lstrip("/").partition("#")[0].partition("?")[0]
                        target = WEB / relp if relp else WEB / "index.html"
                        self.assertTrue(str(target.resolve()).startswith(str(WEB.resolve())), f"{rel}: link escapes web {href}")
                    elif href.startswith("#"):
                        continue
                    else:
                        target = (md.parent / href.partition("#")[0]).resolve()
                        self.assertTrue(str(target).startswith(str(dist.resolve())), f"{rel}: link escapes dist {href}")
                    if target.is_dir():
                        target = target / "index.html"
                    self.assertTrue(target.is_file(), f"{rel}: broken link {href}")


# ---------------------------------------------------------------------------
# A3: interactive demos + local progress/bookmarks
# ---------------------------------------------------------------------------

class InteractiveLearningTests(unittest.TestCase):
    def test_every_web_page_has_one_inline_app_script(self):
        pages = json.loads(read_rel("academy/dist/web/pages.json"))
        expected = {"home"} | {p["id"] for p in pages} | {"glossary", "json-reference", "search", "library"}
        seen = set()
        html_files = sorted(WEB.rglob("*.html"))
        self.assertEqual(len(html_files), 12)
        for fp in html_files:
            rel = fp.relative_to(WEB).as_posix()
            text = fp.read_text(encoding="utf-8")
            m = re.search(r'<body[^>]*data-ams-page="([^"]+)"[^>]*data-ams-type="([^"]+)"', text)
            self.assertIsNotNone(m, rel)
            seen.add(m.group(1))
            self.assertEqual(text.count('<script data-ams-app="academy">'), 1, rel)
            self.assertEqual(text.count("data-ams-app"), 1, rel)
            self.assertIn("ams-academy-v1", text, rel)
            self.assertIn("localStorage", text, rel)
        self.assertEqual(seen, expected)

    def test_content_pages_have_progress_toolbar(self):
        canon = canonical()
        for it in canon.items:
            text = read_rel(f"academy/dist/web{it.url[len('/academy'):]}/index.html")
            with self.subTest(item=it.id):
                self.assertIn('class="learn-bar" data-ams-toolbar', text)
                self.assertIn(f'data-ams-item="{it.id}"', text)
                self.assertIn('data-ams-action="complete" aria-pressed="false"', text)
                self.assertIn('data-ams-action="bookmark" aria-pressed="false"', text)
                self.assertIn("data-ams-state", text)
                self.assertIn(f"data-ams-count>0 / {len(canon.items)} complete<", text)
                self.assertIn("data-ams-continue", text)
                self.assertIn('data-ams-live', text)
                # The embedded item list holds every page so the home panel can render bookmarks.
                for other in canon.items:
                    self.assertIn(f'"id": "{other.id}"'.replace(': ', ':'), text)

    def test_home_has_my_learning_panel(self):
        home = read_rel("academy/dist/web/index.html")
        self.assertIn('id="my-learning"', home)
        self.assertIn("Your progress &amp; bookmarks", home)
        for marker in (
            "data-ams-progress", "data-ams-summary", "data-ams-meter", "data-ams-meter-fill",
            "data-ams-bookmarks", "data-ams-continue",
        ):
            self.assertIn(marker, home)
        self.assertIn('role="progressbar"', home)
        self.assertIn("<noscript>", home)
        self.assertIn("Continue: ", home)
        # Home is the only page with the summary panel.
        lesson = read_rel("academy/dist/web/lessons/coordinates-and-motion/index.html")
        self.assertNotIn("data-ams-progress", lesson)

    def test_interactive_demos_render_on_expected_pages(self):
        cases = {
            "lessons/coordinates-and-motion": (
                "keyframe-motion",
                ('data-demo-input="t"', 'data-demo-input="end"', 'data-demo-input="ease"',
                 'data-demo-out="x"', 'data-demo-out="speed"', 'data-demo-out="alpha"', "smoothstep"),
            ),
            "lessons/rigging-poses": (
                "pivot-rotation",
                ('data-demo-input="angle"', 'data-demo-out="tx"', 'data-demo-out="ty"',
                 'data-demo-out="cos"', 'data-demo-out="sin"'),
            ),
            "science/light-colour-vision": (
                "contrast-check",
                ('data-demo-input="fg"', 'data-demo-input="bg"', 'data-demo-out="l1"',
                 'data-demo-out="l2"', 'data-demo-out="ratio"', 'data-demo-out="aa"', 'data-demo-out="aalarge"'),
            ),
        }
        rows = json.loads(read_rel("academy/dist/web/search-index.json"))
        for route, (demo_id, needles) in cases.items():
            text = read_rel(f"academy/dist/web/{route}/index.html")
            with self.subTest(route=route):
                self.assertIn(f'data-demo="{demo_id}"', text)
                self.assertEqual(text.count(f'data-demo="{demo_id}"'), 1)
                self.assertIn('<canvas class="demo-canvas"', text)
                for needle in needles:
                    self.assertIn(needle, text)
                # The ```demo fence is consumed, not left behind as raw code.
                self.assertNotIn(f"id: {demo_id}", text)
                self.assertNotIn("language-demo", text)
        search_text = " ".join(r["text"] for r in rows)
        for demo_id in ("keyframe-motion", "pivot-rotation", "contrast-check"):
            self.assertNotIn(f"id: {demo_id}", search_text)
            self.assertNotIn(demo_id, search_text)
        # No demo widget leaks onto a page that did not ask for one.
        for route in ("index.html", "paths/foundations-01/index.html", "projects/character-walk/index.html",
                      "tutorials/move-a-character-in-studio/index.html"):
            text = read_rel(f"academy/dist/web/{route}")
            self.assertNotIn('class="demo"', text)
            self.assertNotIn('data-demo="', text)

    def test_offline_helpbook_has_static_demo_fallbacks_only(self):
        offline = read_rel("docs/academy/offline.html")
        for demo_id in ("keyframe-motion", "pivot-rotation", "contrast-check"):
            self.assertIn(f'data-demo-offline="{demo_id}"', offline)
            self.assertNotIn(f'data-demo="{demo_id}"', offline)
        self.assertEqual(offline.count('class="demo-static"'), 3)
        self.assertNotIn('class="demo"', offline)
        for marker in ("data-ams-app", "data-ams-toolbar", "data-ams-progress", "ams-academy-v1", "localStorage"):
            self.assertNotIn(marker, offline)
        # Docs markdown mirrors keep the canonical demo id marker as a readable note, not a widget.
        md = read_rel("docs/academy/lessons/coordinates-and-motion.md")
        self.assertNotIn('data-demo="', md)
        self.assertNotIn('class="demo"', md)


# ---------------------------------------------------------------------------
# A4: recorded tutorial video + WebVTT captions
# ---------------------------------------------------------------------------

class TutorialVideoTests(unittest.TestCase):
    SLUG = "move-a-character-in-studio"
    PLANNED = "pose-a-cutout-character"

    def test_recorded_tutorial_media_targets(self):
        files = built_files()
        media = f"academy/media/tutorials/{self.SLUG}/tutorial.mp4"
        web_media = f"academy/dist/web/media/tutorials/{self.SLUG}/tutorial.mp4"
        web_vtt = f"academy/dist/web/media/tutorials/{self.SLUG}/captions-hi.vtt"
        self.assertIn(web_media, files)
        self.assertIn(web_vtt, files)
        source = ROOT / media
        self.assertTrue(source.is_file(), media)
        self.assertEqual(files[web_media], source.read_bytes())
        self.assertGreater(len(source.read_bytes()), 100_000)
        self.assertTrue((ROOT / web_media).is_file())
        self.assertEqual((ROOT / web_media).read_bytes(), files[web_media])
        self.assertEqual((ROOT / web_vtt).read_text(encoding="utf-8"), files[web_vtt])
        # Only the recorded tutorial ships video/captions; the second one stays planned.
        self.assertEqual(sorted(rel for rel in files if rel.endswith(".mp4")), [web_media])
        self.assertEqual(sorted(rel for rel in files if rel.endswith(".vtt")), [web_vtt])
        self.assertFalse(any(self.PLANNED in rel for rel in files))
        self.assertFalse((ROOT / "academy/media/tutorials" / self.PLANNED).exists())

    def test_recorded_tutorial_video_embed_and_jsonld(self):
        page = read_rel(f"academy/dist/web/tutorials/{self.SLUG}/index.html")
        for needle in (
            '<video class="tutorial-video" controls preload="metadata" playsinline width="1280" height="720">',
            f'<source src="/academy/media/tutorials/{self.SLUG}/tutorial.mp4" type="video/mp4">',
            f'<track kind="captions" src="/academy/media/tutorials/{self.SLUG}/captions-hi.vtt" srclang="hi" label="Hinglish" default>',
            f'href="/academy/media/tutorials/{self.SLUG}/tutorial.mp4" download',
            "3:00 · 1280×720 · Hinglish captions",
            "HTML5 video support nahi karta.",
        ):
            self.assertIn(needle, page)
        self.assertEqual(page.count("<video"), 1)
        self.assertEqual(page.count("<source"), 1)
        self.assertEqual(page.count("<track"), 1)
        objs = [json.loads(x) for x in parse_page(page).jsonld]
        videos = [o for o in objs if o.get("@type") == "VideoObject"]
        self.assertEqual(len(videos), 1)
        v = videos[0]
        self.assertEqual(v["contentUrl"], BASE + f"/academy/media/tutorials/{self.SLUG}/tutorial.mp4")
        self.assertEqual(v["duration"], "PT180S")
        self.assertEqual(v["encodingFormat"], "video/mp4")
        self.assertEqual(v["inLanguage"], "hi-IN")
        self.assertEqual(v["name"], canonical().by_id["tut-move-a-character-in-studio"].title)
        # Planned tutorial: no video block, no VideoObject, no media references.
        planned = read_rel(f"academy/dist/web/tutorials/{self.PLANNED}/index.html")
        self.assertNotIn("<video", planned)
        self.assertNotIn("VideoObject", planned)
        self.assertNotIn("media/tutorials", planned)

    def test_silicon_symphony_tutorial_metadata(self):
        # Placeholder for new deep electronics + AI video asset validation
        canon = canonical()
        self.assertIn("tut-silicon-symphony", [it.id for it in canon.of_type("tutorial")])

    def test_captions_vtt_from_narration_table(self):
        vtt = read_rel(f"academy/dist/web/media/tutorials/{self.SLUG}/captions-hi.vtt")
        self.assertTrue(vtt.startswith("WEBVTT\n\n1\n00:00:00.000 --> 00:00:15.000\n"))
        self.assertNotIn("\r", vtt)
        self.assertTrue(vtt.endswith("\n"))
        blocks = vtt.rstrip("\n").split("\n\n")
        self.assertEqual(blocks[0], "WEBVTT")
        cues = blocks[1:]
        self.assertEqual(len(cues), 7)
        expected_spans = [
            ("00:00:00.000", "00:00:15.000"),
            ("00:00:15.000", "00:00:40.000"),
            ("00:00:40.000", "00:01:05.000"),
            ("00:01:05.000", "00:01:35.000"),
            ("00:01:35.000", "00:02:10.000"),
            ("00:02:10.000", "00:02:35.000"),
            ("00:02:35.000", "00:03:00.000"),
        ]
        for idx, (cue, (start, end)) in enumerate(zip(cues, expected_spans), start=1):
            lines = cue.split("\n")
            self.assertEqual(lines[0], str(idx))
            self.assertEqual(lines[1], f"{start} --> {end}")
            self.assertEqual(len(lines), 3, f"cue {idx} should be id/timing/text")
            self.assertEqual(lines[2], lines[2].strip())
            self.assertNotIn("-->", lines[2])
            self.assertNotIn("**", lines[2])
            self.assertNotIn("`", lines[2])
            self.assertTrue(lines[2])

    def test_embedded_jsonld_information_is_local_only(self):
        page = read_rel("academy/dist/web/tutorials/move-a-character-in-studio/index.html")
        # No third-party origins (analytics, CDNs, fonts, video hosts) on the recorded page.
        origins = set(re.findall(r"https?://([^/\"'<>\s]+)", page))
        self.assertTrue(origins)
        for host in origins:
            self.assertIn(host, {
                "abundanceindiastudio.web.app", "schema.org", "www.w3.org",
            })


# ---------------------------------------------------------------------------
# Disposable fixture + negative cases
# ---------------------------------------------------------------------------

def make_fixture(root):
    acad = root / "academy"
    shutil.copytree(ROOT / "academy" / "content", acad / "content")
    shutil.copytree(ROOT / "academy" / "examples", acad / "examples")
    shutil.copytree(ROOT / "academy" / "media", acad / "media", ignore=shutil.ignore_patterns("*.tmp.mp4"))
    for name in ("glossary.json", "json-index.json", "README.md", "CONTENT-SCHEMA.md"):
        shutil.copy2(ROOT / "academy" / name, acad / name)
    refs = set()
    for md in (acad / "content").rglob("*.md"):
        fm, _body = ab.parse_frontmatter(md.read_text(encoding="utf-8"), md.as_posix())
        refs.update(fm.get("ams") or [])
        refs.update(fm.get("assets") or [])
    glossary = json.loads((acad / "glossary.json").read_text(encoding="utf-8"))
    for term in glossary["terms"]:
        refs.update(term["ams"])
    jindex = json.loads((acad / "json-index.json").read_text(encoding="utf-8"))
    for prop in jindex["properties"]:
        refs.update(m.strip() for m in prop["module"].split(","))
    for rel in sorted(refs):
        if rel.startswith("academy/"):
            continue
        target = root.joinpath(*rel.split("/"))
        if "." in rel.rsplit("/", 1)[-1]:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("# fixture placeholder\n", encoding="utf-8")
        else:
            target.mkdir(parents=True, exist_ok=True)


class NegativeFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = Path(tempfile.mkdtemp(prefix="ams_acad_fixture_"))
        make_fixture(cls._tmp / "base")
        cls.base = cls._tmp / "base"

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._tmp, ignore_errors=True)

    def fresh(self):
        d = Path(tempfile.mkdtemp(dir=self._tmp, prefix="case_"))
        target = d / "repo"
        shutil.copytree(self.base, target)
        return target

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = ab.main(list(args))
        return rc, out.getvalue(), err.getvalue()

    def expect_fail(self, root, *needles, extra=()):
        rc, out, err = self.run_main("--root", str(root), *extra)
        self.assertNotEqual(rc, 0, f"expected failure, stdout={out!r}")
        self.assertIn("Academy validation failed:", err)
        for needle in needles:
            self.assertIn(needle, err)
        return err

    def check(self, root, *needles):
        """Validate fixture with a single mutation; returns stderr from --validate."""
        return self.expect_fail(root, *needles)

    def test_fixture_baseline_is_valid(self):
        root = self.fresh()
        rc, out, err = self.run_main("--root", str(root), "--validate")
        self.assertEqual(rc, 0, err)
        self.assertIn("Academy OK: 7 items", out)

    def test_frontmatter_rejects_non_subset_yaml(self):
        path_file = "academy/content/paths/foundations-01.md"
        lesson_file = "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md"
        cases = [
            ("comment", lesson_file, lambda p: replace_once(p, 'id: "1.1"', 'id: "1.1"\n# comment'), "comments are not allowed"),
            ("inline_hash", lesson_file, lambda p: replace_once(p, 'title: "Coordinates & Motion: X, Y aur Pehla Move"', "title: Coordinates & Motion # note"), "comments are not allowed"),
            ("single_quote", lesson_file, lambda p: replace_once(p, 'slug: "coordinates-and-motion"', "slug: 'coordinates-and-motion'"), "single-quoted strings are not supported"),
            ("block_scalar", lesson_file, lambda p: replace_once(p, 'title: "Coordinates & Motion: X, Y aur Pehla Move"', "title: >"), "unsupported YAML feature"),
            ("nested_indent", lesson_file, lambda p: replace_once(p, "minutes: 20", 'minutes: 20\n  child: "x"'), "nested or indented mappings are not supported"),
            ("tab_indent", lesson_file, lambda p: replace_once(p, "minutes: 20", "minutes: 20\n\tchild: 1"), "tabs are not allowed"),
            ("blank_in_frontmatter", lesson_file, lambda p: replace_once(p, "minutes: 20", "minutes: 20\n"), "blank lines are not allowed"),
            ("missing_value", lesson_file, lambda p: replace_once(p, "minutes: 20", "minutes:"), "has no value"),
            ("duplicate_key", lesson_file, lambda p: replace_once(p, "minutes: 20", "minutes: 20\nminutes: 21"), "duplicate key"),
            ("null_value", lesson_file, lambda p: replace_once(p, "minutes: 20", "minutes: null"), "null is not allowed"),
            ("nested_inline_list", lesson_file, lambda p: replace_once(p, 'ams: ["src/scenes/ad_scene.py", "src/rig2d.py", "src/ad_scene_editor.py"]', 'ams: [["src/rig2d.py"]]'), "nested collections are not allowed"),
            ("unclosed_quote", lesson_file, lambda p: replace_once(p, 'title: "Coordinates & Motion: X, Y aur Pehla Move"', 'title: "Coordinates & Motion: X, Y aur Pehla Move'), "unterminated"),
            ("no_frontmatter", lesson_file, lambda p: write_text(p, "# No frontmatter\n\n## Overview\n"), "must start with '---'"),
            ("unknown_key", path_file, lambda p: replace_once(p, 'updated: "2026-12-23"', 'updated: "2026-12-23"\nextra_key: "x"'), "unknown=['extra_key']"),
            ("missing_key", path_file, lambda p: replace_once(p, "minutes: 120\n", ""), "missing common=['minutes']"),
            ("date_unquoted", path_file, lambda p: replace_once(p, 'updated: "2026-12-23"', "updated: 2026-12-23"), "'updated' must be a quoted YYYY-MM-DD string"),
            ("date_bad", path_file, lambda p: replace_once(p, 'updated: "2026-12-23"', 'updated: "2026-13-40"'), "is not a real calendar date"),
            ("type_mismatch", path_file, lambda p: replace_once(p, 'type: "path"', 'type: "lesson"'), "does not match folder type"),
        ]
        for name, rel, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root / rel)
                needles = ["academy/content/"] + ([needle] if needle else [])
                self.expect_fail(root, *needles)

    def test_frontmatter_type_and_enum_checks(self):
        path_file = "academy/content/paths/foundations-01.md"
        science = "academy/content/science/light-colour-vision.md"
        lesson = "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md"

        def rename_path(p):
            replace_once(p, 'id: "path-foundations-01"', 'id: "path-foundation-01"')
            replace_once(p, 'slug: "foundations-01"', 'slug: "foundation-01"')

        cases = [
            ("seo_title_long", path_file, lambda p: replace_once(p, 'seo_title: "First Pixels — Beginner Path | AMS Academy"', 'seo_title: "' + "x" * 61 + '"'), "limit 60"),
            ("seo_desc_long", path_file, lambda p: replace_once(p, 'seo_description: "Zero se shuru karo: pixels, coordinates, Studio mein character movement, rigging aur science base."', 'seo_description: "' + "y" * 156 + '"'), "limit 155"),
            ("id_slug_mismatch", path_file, lambda p: replace_once(p, 'id: "path-foundations-01"', 'id: "path-foundations-02"'), "id must be"),
            ("slug_filename_mismatch", path_file, rename_path, "filename must be"),
            ("lesson_id_pattern", lesson, lambda p: replace_once(p, 'id: "1.1"', 'id: "lesson-one"'), "lesson id must look like"),
            ("bad_level", path_file, lambda p: replace_once(p, 'level: "beginner"', 'level: "expert"'), "level must be one of"),
            ("bad_status", path_file, lambda p: replace_once(p, 'status: "partial"', 'status: "done"'), "status must be one of"),
            ("track_folder_mismatch", lesson, lambda p: replace_once(p, 'track: "01-digital-foundations"', 'track: "02-2d-graphics-rigging"'), "does not match track folder"),
            ("unknown_track", science, lambda p: replace_once(p, 'track: "cross-track"', 'track: "nowhere"'), "not a known track"),
            ("video_status_bad", "academy/content/tutorials/move-a-character-in-studio.md", lambda p: replace_once(p, 'video_status: "planned"', 'video_status: "maybe"'), "video_status must be one of"),
            ("video_seconds_not_int", "academy/content/tutorials/move-a-character-in-studio.md", lambda p: replace_once(p, "video_seconds: 180", 'video_seconds: "180"'), "must be an integer"),
            ("minutes_not_int", path_file, lambda p: replace_once(p, "minutes: 120", 'minutes: "120"'), "must be an integer"),
            ("minutes_zero", path_file, lambda p: replace_once(p, "minutes: 120", "minutes: 0"), "must be > 0"),
            ("field_not_list", path_file, lambda p: replace_once(p, 'lessons: ["1.1", "2.2"]', 'lessons: "1.1"'), "'lessons' must be an inline list"),
        ]
        for name, rel, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root / rel)
                self.expect_fail(root, needle)

    def test_reference_and_link_checks(self):
        cases = [
            ("broken_body_link",
             "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md",
             lambda p: write_text(p, p.read_text(encoding="utf-8") + "\nSee [missing](../../../nope.md).\n"),
             "does not resolve to an existing file"),
            ("absolute_body_link",
             "academy/content/projects/character-walk.md",
             lambda p: write_text(p, p.read_text(encoding="utf-8") + "\nSee [abs](/academy/content/paths/foundations-01.md).\n"),
             "must be relative, not site-absolute"),
            ("lesson_prereq_ref",
             "academy/content/lessons/02-2d-graphics-rigging/02-rigging-poses.md",
             lambda p: replace_once(p, 'prereqs: ["1.1"]', 'prereqs: ["9.9"]'),
             "prereqs reference '9.9' does not resolve to a lesson"),
            ("path_lesson_ref",
             "academy/content/paths/foundations-01.md",
             lambda p: replace_once(p, 'lessons: ["1.1", "2.2"]', 'lessons: ["1.1", "9.9"]'),
             "lessons reference '9.9' does not resolve to a lesson"),
            ("tutorial_lesson_ref",
             "academy/content/tutorials/move-a-character-in-studio.md",
             lambda p: replace_once(p, 'lesson: "1.1"', 'lesson: "9.9"'),
             "lesson reference '9.9' does not resolve to a lesson"),
            ("science_lesson_ref",
             "academy/content/science/light-colour-vision.md",
             lambda p: replace_once(p, 'lessons: ["1.1"]', 'lessons: ["9.9"]'),
             "lessons reference '9.9' does not resolve to a lesson"),
            ("project_path_ref",
             "academy/content/projects/character-walk.md",
             lambda p: replace_once(p, 'path: "foundations-01"', 'path: "missing-path"'),
             "path reference 'missing-path' does not resolve to a path"),
            ("project_science_ref",
             "academy/content/projects/character-walk.md",
             lambda p: replace_once(p, 'science: ["light-colour-vision"]', 'science: ["no-such-science"]'),
             "science reference 'no-such-science' does not resolve to a science"),
            ("download_missing",
             "academy/content/projects/character-walk.md",
             lambda p: replace_once(p, 'downloads: ["examples/character-walk.json"]', 'downloads: ["examples/missing.json"]'),
             "file does not exist: academy/examples/missing.json"),
            ("download_escapes",
             "academy/content/projects/character-walk.md",
             lambda p: replace_once(p, 'downloads: ["examples/character-walk.json"]', 'downloads: ["../README.md"]'),
             "must stay inside academy/"),
            ("ams_missing",
             "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md",
             lambda p: replace_once(p, 'ams: ["src/scenes/ad_scene.py", "src/rig2d.py", "src/ad_scene_editor.py"]', 'ams: ["src/nope.py"]'),
             "does not exist: src/nope.py"),
            ("asset_missing",
             "academy/content/tutorials/move-a-character-in-studio.md",
             lambda p: replace_once(p, 'assets: ["academy/examples/character-walk.json", "assets/library/chr_sample_01"]', 'assets: ["assets/library/nope"]'),
             "assets/library/nope"),
            ("lesson_json_unknown",
             "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md",
             lambda p: replace_once(p, 'json: ["project.width"', 'json: ["project.not_a_prop"'),
             "json reference 'project.not_a_prop' is not in academy/json-index.json"),
        ]
        for name, rel, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root / rel)
                self.expect_fail(root, needle)

    def test_heading_and_structure_checks(self):
        move = "academy/content/tutorials/move-a-character-in-studio.md"
        lesson = "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md"
        cases = [
            ("heading_rename", lesson, lambda p: replace_once(p, "## Overview", "## Overviews"), "headings must be exactly"),
            ("extra_h1", lesson, lambda p: replace_once(p, "# 1.1 — Coordinates & Motion: X, Y aur Pehla Move\n", "# 1.1 — Coordinates & Motion: X, Y aur Pehla Move\n\n# Extra heading\n"), "body must start with exactly one '# ' heading"),
            ("first_line_not_h1", lesson, lambda p: replace_once(p, "# 1.1 — Coordinates & Motion: X, Y aur Pehla Move", "Intro text\n\n# 1.1 — Coordinates & Motion: X, Y aur Pehla Move"), "first non-blank body line must be the '# ' title heading"),
            ("unknown_h3", move, lambda p: replace_once(p, "### Screen-recording plan", "### Recording plan"), "Video production (future)"),
            ("challenge_marker", move, lambda p: replace_once(p, "**Challenge:**", "**Task:**"), "Practice challenge must start with '**Challenge:** ...'"),
            ("success_marker", move, lambda p: replace_once(p, "**Success criteria:**", "**Done when:**"), "needs '**Success criteria:**'"),
            ("shot_columns", move, lambda p: replace_once(p, "| Shot | Time | Panel | Action | Expected visual | Caption |", "| Shot | Time | Panel | Action | Visual | Caption |"), "Shot list table must have columns"),
        ]
        for name, rel, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root / rel)
                self.expect_fail(root, needle)

    def test_science_checks(self):
        sci = "academy/content/science/light-colour-vision.md"
        cases = [
            ("sources_count", lambda p: replace_once(p, "sources_count: 6", "sources_count: 5"), "sources_count=5 but ## Sources has 6"),
            ("evidence_level", lambda p: replace_once(p, 'evidence: "mixed"', 'evidence: "rumour"'), "evidence must be one of"),
            ("reviewed_on_bad", lambda p: replace_once(p, 'reviewed_on: "2026-12-23"', 'reviewed_on: "23-12-2026"'), "YYYY-MM-DD"),
            ("sources_count_too_low", lambda p: replace_once(p, "sources_count: 6", "sources_count: 2"), "sources_count=2 but ## Sources has 6"),
            ("accessed_missing", lambda p: replace_once(p, "(accessed 2026-12-23)", "(seen 2026-12-23)"), "must include '(accessed YYYY-MM-DD)'"),
        ]
        for name, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root / sci)
                self.expect_fail(root, needle)

    def test_glossary_and_json_index_checks(self):
        glossary_rel = "academy/glossary.json"
        jidx_rel = "academy/json-index.json"

        def edit_json(rel, fn):
            def apply(root):
                path = root / rel
                data = json.loads(path.read_text(encoding="utf-8"))
                fn(data)
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
            return apply

        def g_add_missing_ams(d):
            d["terms"][0]["ams"] = ["src/missing_module.py"]

        def g_dup_slug(d):
            d["terms"][1]["slug"] = d["terms"][0]["slug"]

        def g_bad_schema(d):
            d["schema"] = "wrong/1"

        def g_bad_lesson(d):
            d["terms"][0]["lessons"].append("9.9")

        def g_bad_tutorial(d):
            d["terms"][0]["tutorials"].append("no-such-tutorial")

        def g_unknown_key(d):
            d["terms"][0]["extra"] = 1

        def j_bad_module(d):
            d["properties"][0]["module"] = "src/nope.py"

        def j_dup_path(d):
            d["properties"][1]["path"] = d["properties"][0]["path"]

        def j_bad_schema(d):
            d["schema"] = "wrong/1"

        def j_bad_lesson(d):
            d["properties"][0]["lessons"].append("9.9")

        cases = [
            ("glossary_missing_ams", edit_json(glossary_rel, g_add_missing_ams), "src/missing_module.py"),
            ("glossary_dup_slug", edit_json(glossary_rel, g_dup_slug), "duplicate term slugs found"),
            ("glossary_schema", edit_json(glossary_rel, g_bad_schema), "schema must be"),
            ("glossary_lesson", edit_json(glossary_rel, g_bad_lesson), "lesson ref '9.9' does not resolve"),
            ("glossary_tutorial", edit_json(glossary_rel, g_bad_tutorial), "tutorial ref 'no-such-tutorial' does not resolve"),
            ("glossary_unknown_key", edit_json(glossary_rel, g_unknown_key), "unknown=['extra']"),
            ("json_module_missing", edit_json(jidx_rel, j_bad_module), "src/nope.py"),
            ("json_dup_path", edit_json(jidx_rel, j_dup_path), "duplicate property path"),
            ("json_schema", edit_json(jidx_rel, j_bad_schema), "schema must be"),
            ("json_lesson", edit_json(jidx_rel, j_bad_lesson), "lesson ref '9.9' does not resolve"),
            ("glossary_invalid_json", lambda root: write_text(root / glossary_rel, "{ not json"), "invalid JSON"),
            ("json_index_invalid_json", lambda root: write_text(root / jidx_rel, "{ not json"), "invalid JSON"),
        ]
        for name, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root)
                self.expect_fail(root, needle)

        for name, fn, needle in [
            ("glossary_missing_file", lambda root: (root / glossary_rel).unlink(), "body link '../../glossary.json' does not resolve to an existing file (academy/glossary.json)"),
            ("json_index_missing_file", lambda root: (root / jidx_rel).unlink(), "body link '../../json-index.json' does not resolve to an existing file (academy/json-index.json)"),
        ]:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root)
                self.expect_fail(root, needle)

    def test_examples_and_folder_checks(self):
        def edit_example(text):
            def apply(root):
                write_text(root / "academy/examples/character-walk.json", text)
            return apply

        def rogue_content(root):
            write_text(root / "academy/content/rogue.md", "# Rogue\n")

        def rogue_lesson(root):
            write_text(root / "academy/content/lessons/rogue.md", "# Rogue\n")

        def rogue_folder(root):
            (root / "academy/content/misc").mkdir()

        def unexpected_entry(root):
            write_text(root / "academy/content/tutorials/notes.txt", "x")

        def duplicate_content(root):
            src = root / "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md"
            text = src.read_text(encoding="utf-8").replace(
                'track: "01-digital-foundations"', 'track: "02-2d-graphics-rigging"', 1
            )
            write_text(root / "academy/content/lessons/02-2d-graphics-rigging/01-coordinates-and-motion.md", text)

        cases = [
            ("example_invalid_json", edit_example("{ not json"), "invalid JSON"),
            ("example_root_not_object", edit_example("[]\n"), "example project root must be a JSON object"),
            ("rogue_content_file", rogue_content, "unknown content folder/file"),
            ("rogue_lesson_file", rogue_lesson, "lessons must live in a track folder"),
            ("rogue_content_folder", rogue_folder, "unknown content folder/file"),
            ("unexpected_entry", unexpected_entry, "unexpected non-content entry"),
            ("duplicate_lesson_content", duplicate_content, "duplicate id '1.1'"),
            ("examples_dir_missing", lambda root: shutil.rmtree(root / "academy/examples"), "academy/examples/character-walk.json"),
            ("content_dir_missing", lambda root: shutil.rmtree(root / "academy/content"), "academy/content/: folder not found"),
        ]
        for name, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root)
                self.expect_fail(root, needle)

    def test_recorded_tutorial_requires_canonical_video(self):
        root = self.fresh()
        (root / "academy/media/tutorials/move-a-character-in-studio/tutorial.mp4").unlink()
        rc, out, err = self.run_main("--root", str(root))
        self.assertEqual(rc, 1)
        self.assertIn("academy/media/tutorials/move-a-character-in-studio/tutorial.mp4 is missing", err)
        self.assertIn("scripts/academy_video.py", err)
        self.assertFalse((root / "docs/academy").exists())
        self.assertFalse((root / "academy/dist").exists())

    def test_demo_block_validation(self):
        lesson = "academy/content/lessons/01-digital-foundations/01-coordinates-and-motion.md"
        cases = [
            ("unknown_demo", lesson,
             lambda p: replace_once(p, "id: keyframe-motion", "id: no-such-demo"),
             "unknown demo id 'no-such-demo'"),
            ("malformed_demo", lesson,
             lambda p: replace_once(p, "id: keyframe-motion", "keyframe-motion"),
             "demo block lines must be 'key: value'"),
            ("extra_demo_key", lesson,
             lambda p: replace_once(p, "id: keyframe-motion", "id: keyframe-motion\nspeed: 2"),
             "demo block must contain exactly 'id: <demo-id>'"),
            ("duplicate_demo_same_page", lesson,
             lambda p: write_text(p, p.read_text(encoding="utf-8") + "\n```demo\nid: keyframe-motion\n```\n"),
             "duplicate demo id 'keyframe-motion'"),
            ("demo_on_other_page_has_own_id", "academy/content/science/light-colour-vision.md",
             lambda p: replace_once(p, "id: contrast-check", "id: keyframe-motion"),
             None),  # valid: uniqueness is per page, not global
        ]
        for name, rel, fn, needle in cases:
            with self.subTest(case=name):
                root = self.fresh()
                fn(root / rel)
                if needle is None:
                    rc, out, err = self.run_main("--root", str(root), "--validate")
                    self.assertEqual(rc, 0, err)
                else:
                    self.expect_fail(root, needle)

    def test_build_writes_targets_into_fixture_only(self):
        root = self.fresh()
        rc, out, err = self.run_main("--root", str(root))
        self.assertEqual(rc, 0, err)
        self.assertIn("wrote 51 files under docs/academy/ and academy/dist/", out)
        generated = {p.relative_to(root).as_posix() for p in (root / "docs/academy").rglob("*") if p.is_file()}
        generated |= {p.relative_to(root).as_posix() for p in (root / "academy/dist").rglob("*") if p.is_file()}
        self.assertEqual(len(generated), 51)
        self.assertEqual(generated, set(built_files()))
        rc, out, err = self.run_main("--root", str(root), "--check")
        self.assertEqual(rc, 0, err)
        self.assertIn("Academy check OK", out)
        self.assertEqual(ab.compare_targets(root, built_files()), [])

    def test_drift_detection_reports_changed_missing_stale_without_writing(self):
        root = self.fresh()
        rc, out, err = self.run_main("--root", str(root), "--check")
        self.assertEqual(rc, 1)
        self.assertIn("Academy drift detected", err)
        self.assertIn("missing: academy/dist/exercises/move-a-character-in-studio.md", err)
        self.assertFalse((root / "docs/academy").exists())
        self.assertFalse((root / "academy/dist").exists())

        rc, out, err = self.run_main("--root", str(root))
        self.assertEqual(rc, 0, err)
        # 1. hand-edited generated file
        readme = root / "docs/academy/README.md"
        readme.write_text(readme.read_text(encoding="utf-8") + "\nhand edit\n", encoding="utf-8")
        rc, out, err = self.run_main("--root", str(root), "--check")
        self.assertEqual(rc, 1)
        self.assertIn("changed: docs/academy/README.md", err)
        self.assertIn("hand edit", readme.read_text(encoding="utf-8"), "--check must not write")
        # 2. extra / stale file
        rc, out, err = self.run_main("--root", str(root))
        self.assertEqual(rc, 0, err)
        write_text(root / "docs/academy/old-pilot.md", "# old\n")
        write_text(root / "academy/dist/web/extra.html", "<!DOCTYPE html>")
        rc, out, err = self.run_main("--root", str(root), "--check")
        self.assertEqual(rc, 1)
        self.assertIn("stale (not generated): docs/academy/old-pilot.md", err)
        self.assertIn("stale (not generated): academy/dist/web/extra.html", err)
        rc, out, err = self.run_main("--root", str(root))
        self.assertEqual(rc, 0, err)
        self.assertFalse((root / "docs/academy/old-pilot.md").exists())
        self.assertFalse((root / "academy/dist/web/extra.html").exists())
        # 3. missing generated file
        (root / "academy/dist/web/robots.txt").unlink()
        rc, out, err = self.run_main("--root", str(root), "--check")
        self.assertEqual(rc, 1)
        self.assertIn("missing: academy/dist/web/robots.txt", err)
        rc, out, err = self.run_main("--root", str(root))
        self.assertEqual(rc, 0, err)
        self.assertTrue((root / "academy/dist/web/robots.txt").is_file())

    def test_validate_writes_nothing(self):
        root = self.fresh()
        rc, out, err = self.run_main("--root", str(root), "--validate")
        self.assertEqual(rc, 0, err)
        self.assertFalse((root / "docs").exists())
        self.assertFalse((root / "academy/dist").exists())

    def test_custom_base_url_and_invalid_base_url(self):
        root = self.fresh()
        rc, out, err = self.run_main("--root", str(root), "--validate", "--base-url", "ftp://nope")
        self.assertEqual(rc, 1)
        self.assertIn("invalid --base-url", err)
        rc, out, err = self.run_main("--root", str(root), "--base-url", "https://example.test/studio/")
        self.assertEqual(rc, 0, err)
        base = "https://example.test/studio"
        home = (root / "academy/dist/web/index.html").read_text(encoding="utf-8")
        self.assertIn(f'<link rel="canonical" href="{base}/academy">', home)
        self.assertIn(f'<meta property="og:url" content="{base}/academy">', home)
        lesson = (root / "academy/dist/web/lessons/coordinates-and-motion/index.html").read_text(encoding="utf-8")
        self.assertIn(f'<link rel="canonical" href="{base}/academy/lessons/coordinates-and-motion">', lesson)
        sitemap = (root / "academy/dist/web/sitemap.xml").read_text(encoding="utf-8")
        self.assertIn(f"<loc>{base}/academy</loc>", sitemap)
        self.assertNotIn("abundanceindiastudio.web.app", sitemap)
        robots = (root / "academy/dist/web/robots.txt").read_text(encoding="utf-8")
        self.assertIn(f"Sitemap: {base}/academy/sitemap.xml", robots)
        # Canonical links between content docs stay root-relative, site paths stay /academy/...
        self.assertIn('href="/academy/tutorials/move-a-character-in-studio"', lesson)
        offline = (root / "docs/academy/offline.html").read_text(encoding="utf-8")
        self.assertNotIn("example.test", offline)
        self.assertNotIn('rel="canonical"', offline)
        # Default base on the same fixture differs and --check then reports drift.
        rc, out, err = self.run_main("--root", str(root), "--check")
        self.assertEqual(rc, 1)
        self.assertIn("changed: academy/dist/web/index.html", err)
        self.assertNotIn("example.test", err)


if __name__ == "__main__":
    unittest.main()
