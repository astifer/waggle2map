"""Validate the static site and README entry points without a network connection."""

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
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
            if name == "id":
                self.ids.append(value)
            if name in ("href", "src") and value:
                self.resources.append(value)


class Pages(unittest.TestCase):
    def test_entry_points(self):
        nav = (ROOT / "journal/menu.js").read_text(encoding="utf-8")
        routes = re.findall(r"^ *\['([a-z0-9-]+[.]html)',", nav, re.M)
        self.assertEqual(len(routes), len(set(routes)))
        self.assertIn("index.html", routes)
        self.assertIn("map.html", routes)
        for name, query in [("README.md", ""), ("README_RU.md", "lang=ru")]:
            md = (ROOT / name).read_text(encoding="utf-8")
            entries = re.findall(re.escape(BASE) + r"([^)]*)[)]", md)
            self.assertEqual([urlsplit(e).path or "index.html" for e in entries], routes)
            self.assertTrue(all(urlsplit(e).query == query for e in entries))
            for file in routes:
                self.assertTrue((ROOT / file).is_file(), file)

    def test_local_links(self):
        for file in ROOT.glob("*.html"):
            page = Page(file)
            self.assertIn("journal/menu.js", page.resources)
            self.assertEqual(len(set(page.ids)), len(page.ids), file.name)
            for resource in page.resources:
                url = urlsplit(resource)
                if url.scheme or url.netloc:
                    continue
                with self.subTest(page=file.name, link=resource):
                    if url.path:
                        self.assertFalse(url.path.startswith("/"))
                        self.assertTrue((ROOT / url.path).is_file())
                    elif url.fragment:
                        self.assertIn(url.fragment, page.ids)


if __name__ == "__main__":
    unittest.main()
