"""Offline integrity checks for the published portfolio, run by the Pages workflow."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json
import struct
import unittest
import xml.etree.ElementTree as ET

SITE = Path(__file__).resolve().parents[1] / "site"
BASE = "https://iron-prog.github.io/"
PAGES = {
    "index.html": BASE,
    "resume.html": BASE + "resume.html",
    "sbom-case-study.html": BASE + "sbom-case-study.html",
    "picard-case-study.html": BASE + "picard-case-study.html",
    "rowtrellis-case-study.html": BASE + "rowtrellis-case-study.html",
}


class Document(HTMLParser):
    def __init__(self, file):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.meta = {}
        self.title = []
        self.schema = []
        self.in_title = False
        self.in_schema = False
        self.feed(file.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        self.elements.append((tag, data))
        if tag == "meta":
            key = data.get("name") or data.get("property")
            if key and "content" in data:
                self.meta.setdefault(key, []).append(data["content"])
        if tag == "title":
            self.in_title = True
        if tag == "script" and data.get("type") == "application/ld+json":
            self.in_schema = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_schema = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        if self.in_schema:
            self.schema.append(data)

    def tags(self, tag):
        return [attrs for name, attrs in self.elements if name == tag]

    def ids(self):
        return [attrs["id"] for _, attrs in self.elements if "id" in attrs]


class PortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {name: Document(SITE / name) for name in PAGES}

    def test_unique_page_metadata_and_canonical_urls(self):
        titles, descriptions = set(), set()
        for name, url in PAGES.items():
            with self.subTest(page=name):
                doc = self.docs[name]
                title = "".join(doc.title).strip()
                self.assertTrue(title)
                titles.add(title)
                self.assertEqual(len(doc.meta.get("description", [])), 1)
                descriptions.add(doc.meta["description"][0])
                self.assertEqual([x["href"] for x in doc.tags("link")
                                  if x.get("rel") == "canonical"], [url])
                for key, value in {
                    "og:url": url,
                    "og:title": title,
                    "og:description": doc.meta["description"][0],
                    "og:image": BASE + "social-preview.png",
                    "twitter:card": "summary_large_image",
                    "twitter:title": title,
                    "twitter:image": BASE + "social-preview.png",
                }.items():
                    self.assertEqual(doc.meta.get(key), [value], key)
        self.assertEqual(len(titles), len(PAGES))
        self.assertEqual(len(descriptions), len(PAGES))

    def test_sitemap_and_robots(self):
        namespace = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        sitemap = ET.parse(SITE / "sitemap.xml")
        urls = [loc.text for loc in sitemap.findall("./s:url/s:loc", namespace)]
        self.assertCountEqual(urls, PAGES.values())
        self.assertIn("Sitemap: " + BASE + "sitemap.xml",
                      (SITE / "robots.txt").read_text())

    def test_share_images_have_expected_png_dimensions(self):
        for name, size in [("social-preview.png", (1200, 630)),
                           ("favicon.png", (64, 64))]:
            with self.subTest(file=name):
                header = (SITE / name).read_bytes()[:24]
                self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(header[12:16], b"IHDR")
                self.assertEqual(struct.unpack(">II", header[16:24]), size)
        self.assertLess((SITE / "social-preview.png").stat().st_size, 300_000)

    def test_internal_assets_links_and_fragments(self):
        for name, doc in self.docs.items():
            for tag, attrs in doc.elements:
                link = attrs.get("href") if tag in ("a", "link") else attrs.get("src")
                if not link:
                    continue
                parsed = urlsplit(link)
                if parsed.scheme or parsed.netloc:
                    continue
                with self.subTest(page=name, link=link):
                    target = unquote(parsed.path) or name
                    self.assertTrue((SITE / target).is_file(), target)
                    if parsed.fragment:
                        self.assertIn(target, self.docs)
                        self.assertIn(parsed.fragment, self.docs[target].ids())

    def test_keyboard_navigation_and_landmarks(self):
        for name, doc in self.docs.items():
            with self.subTest(page=name):
                self.assertEqual(doc.tags("html")[0].get("lang"), "en")
                self.assertEqual(len(doc.tags("h1")), 1)
                self.assertEqual(len(set(doc.ids())), len(doc.ids()))
                self.assertEqual(len(doc.tags("main")), 1)
                self.assertEqual(doc.tags("main")[0].get("tabindex"), "-1")
                self.assertEqual(doc.tags("main")[0].get("id"), "main")
                self.assertTrue(any("skip" in a.get("class", "").split()
                                    and a.get("href") == "#main"
                                    for a in doc.tags("a")))
                for nav in doc.tags("nav"):
                    self.assertTrue(nav.get("aria-label"))
                for a in doc.tags("a"):
                    if a.get("target") == "_blank":
                        self.assertIn("noopener", a.get("rel", "").split())
        home = self.docs["index.html"]
        nav = next(a for a in home.tags("button") if a.get("id") == "menu-button")
        self.assertEqual(nav.get("aria-controls"), "menu")
        self.assertEqual(nav.get("aria-expanded"), "false")
        self.assertIn("hidden", nav)
        for name in ("top", "recognition", "work", "experience", "activity", "about", "contact"):
            target = next(a for _, a in home.elements if a.get("id") == name)
            self.assertEqual(target.get("tabindex"), "-1")
        filters = [a for a in home.tags("button") if "data-filter" in a]
        self.assertTrue(filters)
        self.assertTrue(all(a.get("aria-controls") == "project-grid" for a in filters))
        self.assertEqual(sum(a["aria-pressed"] == "true" for a in filters), 1)
        self.assertTrue(any("filters" in a.get("class", "").split()
                            and "hidden" in a for a in home.tags("div")))
        self.assertTrue(any(a.get("id") == "filter-status" and a.get("role") == "status"
                            for a in home.tags("p")))

    def test_rowtrellis_case_study_evidence(self):
        case = self.docs["rowtrellis-case-study.html"]
        links = {a.get("href") for a in case.tags("a")}
        repo = "https://github.com/iron-prog/rowtrellis"
        self.assertIn(repo, links)
        for doc in ("verification.md", "architecture.md", "data-model.md",
                    "workflow.md", "comparison.md", "approval.md", "processing.md",
                    "auth-api.md", "production.md", "release-readiness.md",
                    "screenshots.md"):
            self.assertIn(repo + "/blob/main/docs/" + doc, links)
        self.assertIn(repo + "/actions/workflows/ci.yml", links)
        self.assertIn("resume.html", links)
        resume_links = {a.get("href") for a in self.docs["resume.html"].tags("a")}
        self.assertIn("rowtrellis-case-study.html", resume_links)
        home = self.docs["index.html"]
        self.assertTrue(any("rowtrellis-feature" in a.get("class", "").split()
                            for a in home.tags("article")))
        content = (SITE / "rowtrellis-case-study.html").read_text(encoding="utf-8")
        for marker in ("421", "93.09%", "41", "51", "pilot release candidate",
                       "not PostgreSQL row-level security"):
            self.assertIn(marker, content)

    def test_recruiter_evidence_and_profile_stay_available(self):
        home = self.docs["index.html"]
        links = {a.get("href") for a in home.tags("a")}
        self.assertIn("resume.html", links)
        self.assertIn("sbom-case-study.html", links)
        self.assertIn("picard-case-study.html", links)
        self.assertIn("rowtrellis-case-study.html", links)
        self.assertTrue(any(url and url.startswith("https://dev.to/") for url in links))
        self.assertIn("https://picard-docs.musicbrainz.org/en/latest/about_picard/acknowledgements.html", links)
        self.assertIn("https://github.com/hiero-hackers/analytics/pull/746", links)
        self.assertIn("https://github.com/metabrainz/picard/pull/3710", links)
        self.assertIn("repositories", home.ids())
        self.assertTrue(any(a.get("href") == "Deepak_Tiwari_Resume.pdf"
                            and "download" in a for a in home.tags("a")))
        self.assertNotIn("activity-repos-list", home.ids())
        self.assertNotIn("activity-open", home.ids())
        self.assertNotIn("activity-merged", home.ids())
        self.assertNotIn("activity-authored", home.ids())
        self.assertEqual([a["datetime"] for a in home.tags("time")],
                         ["2026-08", "2026-07", "2025-12"])
        profile = json.loads("".join(home.schema))
        self.assertEqual(profile["@type"], "ProfilePage")
        self.assertEqual(profile["mainEntity"]["@type"], "Person")
        self.assertEqual(profile["mainEntity"]["name"], "Deepak Tiwari")
        self.assertIn("https://github.com/iron-prog", profile["mainEntity"]["sameAs"])


if __name__ == "__main__":
    unittest.main()
