from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from urllib.parse import urlsplit, parse_qs
from xml.etree import ElementTree
from deploy.policies import build, EMAIL, PAGES

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.urls.append(dict(attrs)["href"])
        if tag in {"script","form","iframe"}:
            raise AssertionError("Public policy pages should be static")

class PolicyTests(TestCase):
    def test_public_routes(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            build(dest)
            site = ElementTree.parse(dest/"sitemap.xml")
            landing = Path("deploy/landing.html").read_text()
            for slug in PAGES:
                source = (dest/(slug+".html")).read_text()
                self.assertIn(EMAIL, source)
                self.assertIn('href="/'+slug+'"', landing)
                self.assertTrue(any(n.text and n.text.endswith("/"+slug) for n in site.iter()))
                parser = Links()
                parser.feed(source)
                for href in parser.urls:
                    url = urlsplit(href)
                    self.assertIn(url.scheme, ("","https","mailto"))
                    if not url.scheme:
                        self.assertIn(url.path, ["/", *["/"+x for x in PAGES]])
                if slug == "delete-account":
                    request = next(urlsplit(x) for x in parser.urls if "subject=" in x)
                    self.assertEqual(request.path, EMAIL)
                    self.assertEqual(parse_qs(request.query)["subject"], ["Backsy account deletion request"])
