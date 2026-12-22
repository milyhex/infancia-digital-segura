import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "https://proyectodeva.com.ar"
PUBLIC_PAGES = (
    Path("index.html"),
    Path("blog.html"),
    Path("deva.html"),
    Path("glosario.html"),
    Path("posts/adultos-haciendose-pasar-por-ninos.html"),
    Path("posts/como-hablar-sin-miedo.html"),
    Path("posts/grooming-como-empieza.html"),
    Path("posts/guia-tiktok-para-familias.html"),
    Path("posts/senales-alerta-juegos-online.html"),
    Path("posts/tiktok-diseno-adictivo-multa-europa.html"),
)


class DocumentParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title_parts = []
        self.title_count = 0
        self.in_title = False
        self.meta = []
        self.links = []
        self.images = []
        self.ids = []
        self.nav_links = []
        self._nav_links = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)

        if tag == "title":
            self.title_count += 1
            self.in_title = True
        elif tag == "meta":
            self.meta.append(attributes)
        elif tag == "link":
            self.links.append(attributes)
        elif tag == "a":
            self.links.append(attributes)
            if self._nav_links is not None:
                self._nav_links.append(attributes)
        elif tag == "img":
            self.images.append(attributes)
        elif tag == "nav" and "nav" in attributes.get("class", "").split():
            self._nav_links = []

        if "id" in attributes:
            self.ids.append(attributes["id"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "nav" and self._nav_links is not None:
            self.nav_links.append(self._nav_links)
            self._nav_links = None

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)

    @property
    def title(self):
        return " ".join("".join(self.title_parts).split())

    def metadata(self):
        values = {}
        for item in self.meta:
            key = item.get("name") or item.get("property")
            if key:
                values.setdefault(key, []).append(item.get("content"))
        return values


def parse(path):
    parser = DocumentParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def local_target(page, reference):
    reference = reference.split("#", 1)[0].split("?", 1)[0]
    if not reference:
        return None
    if reference == "/":
        return ROOT / "index.html"
    target = (page.parent / reference).resolve()
    if target.is_dir():
        target /= "index.html"
    return target


class SiteValidationTests(unittest.TestCase):
    def test_public_pages_exist(self):
        for page in PUBLIC_PAGES:
            self.assertTrue((ROOT / page).is_file(), page)

    def test_local_links_and_resources_exist(self):
        for relative_page in PUBLIC_PAGES:
            page = ROOT / relative_page
            parser = parse(page)
            references = [item.get("href") for item in parser.links]
            references += [item.get("src") for item in parser.images]

            for reference in references:
                if not reference or reference.startswith(
                    ("mailto:", "http:", "https:", "javascript:")
                ):
                    continue
                if reference.startswith("#"):
                    if reference != "#":
                        self.assertIn(reference[1:], parser.ids, f"{page}: {reference}")
                    continue
                target = local_target(page, reference)
                self.assertIsNotNone(target)
                self.assertTrue(target.is_file(), f"{page}: {reference}")

    def test_no_duplicate_ids_and_images_have_alt(self):
        for relative_page in PUBLIC_PAGES:
            page = ROOT / relative_page
            parser = parse(page)
            self.assertEqual(len(parser.ids), len(set(parser.ids)), page)
            for image in parser.images:
                self.assertIn("alt", image, f"{page}: imagen sin alt")

    def test_css_and_javascript_references(self):
        for relative_page in PUBLIC_PAGES:
            parser = parse(ROOT / relative_page)
            for link in parser.links:
                if "stylesheet" in link.get("rel", "").split():
                    if link.get("href", "").startswith(("http:", "https:")):
                        continue
                    target = local_target(ROOT / relative_page, link.get("href", ""))
                    self.assertIsNotNone(target)
                    self.assertTrue(target.is_file(), link.get("href"))

            text = (ROOT / relative_page).read_text(encoding="utf-8")
            for source in self._script_sources(text):
                if source.startswith(("http:", "https:")):
                    continue
                target = local_target(ROOT / relative_page, source)
                self.assertIsNotNone(target)
                self.assertTrue(target.is_file(), source)

    @staticmethod
    def _script_sources(text):
        parser = HTMLParser()
        sources = []

        class ScriptParser(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "script":
                    source = dict(attrs).get("src")
                    if source:
                        sources.append(source)

        ScriptParser().feed(text)
        return sources

    def test_seo_metadata_is_present_and_unique(self):
        titles = []
        descriptions = []
        canonicals = []

        for relative_page in PUBLIC_PAGES:
            parser = parse(ROOT / relative_page)
            metadata = parser.metadata()
            self.assertEqual(parser.title_count, 1, relative_page)
            self.assertTrue(parser.title, relative_page)
            self.assertEqual(len(metadata.get("description", [])), 1, relative_page)
            self.assertTrue(metadata["description"][0], relative_page)
            canonical = self._single(metadata, "canonical", parser.links, relative_page)
            self.assertTrue(canonical.startswith(DOMAIN), canonical)
            self.assertEqual(metadata.get("og:url"), [canonical], relative_page)
            image = self._single_metadata(metadata, "og:image", relative_page)
            twitter_image = self._single_metadata(metadata, "twitter:image", relative_page)
            self.assertEqual(image, twitter_image, relative_page)
            image_path = Path(urlparse(image).path.lstrip("/"))
            self.assertTrue((ROOT / image_path).is_file(), image)
            titles.append(parser.title)
            descriptions.append(metadata["description"][0])
            canonicals.append(canonical)

        self.assertEqual(len(titles), len(set(titles)))
        self.assertEqual(len(descriptions), len(set(descriptions)))
        self.assertEqual(len(canonicals), len(set(canonicals)))

    @staticmethod
    def _single_metadata(metadata, key, page):
        values = metadata.get(key, [])
        if len(values) != 1:
            raise AssertionError(f"{page}: {key} debe aparecer una sola vez")
        return values[0]

    @staticmethod
    def _single(metadata, key, links, page):
        if key == "canonical":
            values = [link.get("href") for link in links if link.get("rel") == "canonical"]
        else:
            values = metadata.get(key, [])
        if len(values) != 1:
            raise AssertionError(f"{page}: {key} debe aparecer una sola vez")
        return values[0]

    def test_sitemap_matches_indexable_pages(self):
        sitemap = ElementTree.parse(ROOT / "sitemap.xml")
        namespace = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = [element.text for element in sitemap.findall("sm:url/sm:loc", namespace)]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertTrue(all(url.startswith(DOMAIN) for url in urls))

        expected = set()
        for relative_page in PUBLIC_PAGES:
            parser = parse(ROOT / relative_page)
            canonical = [
                link.get("href")
                for link in parser.links
                if link.get("rel") == "canonical"
            ]
            self.assertEqual(len(canonical), 1, relative_page)
            expected.add(canonical[0])

        self.assertEqual(set(urls), expected)
        for url in urls:
            path_text = urlparse(url).path.lstrip("/")
            path = Path(path_text) if path_text else Path("index.html")
            self.assertTrue((ROOT / path).is_file(), url)

    def test_robots_txt_references_sitemap(self):
        robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Sitemap: https://proyectodeva.com.ar/sitemap.xml", robots)

    def test_navigation_active_state(self):
        expected = {
            Path("index.html"): ("/", "page"),
            Path("blog.html"): ("blog.html", "page"),
            Path("deva.html"): ("deva.html", "page"),
            Path("glosario.html"): ("glosario.html", "page"),
        }
        for article in PUBLIC_PAGES[4:]:
            expected[article] = ("../blog.html", "location")

        for relative_page, (href, current) in expected.items():
            parser = parse(ROOT / relative_page)
            self.assertEqual(len(parser.nav_links), 1, relative_page)
            active = [
                link
                for link in parser.nav_links[0]
                if "active" in link.get("class", "").split()
            ]
            self.assertEqual(len(active), 1, relative_page)
            self.assertEqual(active[0].get("href"), href, relative_page)
            self.assertEqual(active[0].get("aria-current"), current, relative_page)

    def test_basic_accessibility_markup(self):
        for relative_page in PUBLIC_PAGES:
            parser = parse(ROOT / relative_page)
            skip_links = [
                link
                for link in parser.links
                if "skip-link" in link.get("class", "").split()
            ]
            self.assertEqual(len(skip_links), 1, relative_page)
            self.assertEqual(skip_links[0].get("href"), "#main-content")
            self.assertIn("main-content", parser.ids)

        chatbot = parse(ROOT / "chatbot.html")
        text = (ROOT / "chatbot.html").read_text(encoding="utf-8")
        self.assertIn('role="dialog"', text)
        self.assertIn('aria-modal="false"', text)
        self.assertIn('aria-labelledby="chatTitle"', text)
        self.assertIn('role="log"', text)
        self.assertIn('aria-live="polite"', text)
        self.assertIn('aria-label="Enviar mensaje"', text)
        self.assertIn('aria-label="Cerrar chat"', text)
        self.assertTrue(chatbot.title_count == 0)

    def test_javascript_syntax(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js es necesario para validar JavaScript")
        for script in ("chatbot.js", "posts/compartirblog.js"):
            result = subprocess.run(
                [node, "--check", script],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_user_input_is_rendered_as_text(self):
        source = (ROOT / "chatbot.js").read_text(encoding="utf-8")
        self.assertIn("userMsg.innerText = originalText", source)
        self.assertNotIn("innerHTML = originalText", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
