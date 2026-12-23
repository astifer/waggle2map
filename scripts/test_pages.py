"""Validate the static site and README entry points without a network connection."""

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs"
BASE = "https://astifer.github.io/waggle2map/"


class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.resources = []
        self.ids = []
        self.feed(file.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attributes):
        for name, value in attributes:
            if tag == "meta" and name == "content" and dict(attributes).get("property") == "og:image":
                self.resources.append(value.removeprefix(BASE))
            if name == "id":
                self.ids.append(value)
            if name in ("href", "src") and value:
                self.resources.append(value)


class Pages(unittest.TestCase):
    def test_publication_root(self):
        self.assertTrue((SITE / ".nojekyll").is_file())
        self.assertFalse(list(ROOT.glob("*.html")))
        for name in ("README.md", "README_RU.md"):
            for src in re.findall(r'(?:srcset|src)="([^"]+)"', (ROOT / name).read_text()):
                with self.subTest(cover=src):
                    self.assertTrue((ROOT / src).is_file())

    def test_satellite_layers(self):
        folder = SITE / "data/satellite"
        report = json.loads((folder / "report.json").read_text())
        for site in report["sites"]:
            for suffix in [".jpg", "-mask.png"] + (["-june.jpg"] if site.get("june") else []):
                file = folder / (site["site"] + suffix)
                self.assertTrue(file.is_file(), file)

    def test_entry_points(self):
        nav = (SITE / "web/shared/menu.js").read_text(encoding="utf-8")
        routes = re.findall(r"^ *\['([a-z0-9-]+[.]html)',", nav, re.M)
        self.assertEqual(len(routes), len(set(routes)))
        self.assertIn("index.html", routes)
        self.assertIn("map.html", routes)
        self.assertEqual(set(routes), {file.name for file in SITE.glob("*.html")})
        for name, query in [("README.md", ""), ("README_RU.md", "lang=ru")]:
            md = (ROOT / name).read_text(encoding="utf-8")
            entries = re.findall(re.escape(BASE) + r"([^)]*)[)]", md)
            self.assertEqual([urlsplit(e).path or "index.html" for e in entries], routes)
            self.assertTrue(all(urlsplit(e).query == query for e in entries))
            for file in routes:
                self.assertTrue((SITE / file).is_file(), file)

    def test_documentation_and_styles(self):
        documents = [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("research/**/*.md")]
        for file in [*documents, *(SITE / "web").rglob("*.css")]:
            pattern = r"url\(([^)]+)\)" if file.suffix == ".css" else r"\]\(([^)\s]+)\)"
            for raw in re.findall(pattern, file.read_text(encoding="utf-8")):
                url = urlsplit(raw.strip(" '\""))
                if url.path and not url.scheme and not url.netloc:
                    with self.subTest(file=file.name, link=url.path):
                        target = (file.parent / url.path).resolve()
                        if file.suffix == ".css":
                            self.assertIn(SITE, target.parents)
                        self.assertTrue(target.exists())

    def test_demo_observations(self):
        script = (SITE / "research/landscape/view.js").read_text(encoding="utf-8")
        data = json.loads(script.split("=", 1)[1].strip().rstrip(";"))
        ids = set()
        for group in data["groups"].values():
            self.assertIn(group["layer"], data["layers"])
            for row in group["rows"]:
                self.assertNotIn(row["id"], ids)
                ids.add(row["id"])
                for point in [row["hiveXY"], row["target"], row["pred"]["single"]]:
                    x, y = point[:2]
                    self.assertTrue(114 <= x <= 228 and 76 <= y <= 162, row["id"])
                for model in ["single", "history", "combined"]:
                    self.assertGreaterEqual(row["pred"][model][2], 0)
        self.assertEqual(len(ids), 859)

    def test_local_links(self):
        for file in SITE.glob("*.html"):
            page = Page(file)
            self.assertIn("web/shared/menu.js", page.resources)
            self.assertEqual(len(set(page.ids)), len(page.ids), file.name)
            for resource in page.resources:
                url = urlsplit(resource)
                if url.scheme or url.netloc:
                    continue
                with self.subTest(page=file.name, link=resource):
                    if url.path:
                        self.assertFalse(url.path.startswith("/"))
                        target = (SITE / url.path).resolve()
                        self.assertIn(SITE, target.parents)
                        self.assertTrue(target.is_file())
                    elif url.fragment:
                        self.assertIn(url.fragment, page.ids)


if __name__ == "__main__":
    unittest.main()
