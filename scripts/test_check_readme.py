from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from check_readme import Profile, checks, comparable_structure, link_resolves, render_readme


def parse(html, github=False):
    profile = Profile(github=github)
    profile.feed(html)
    profile.close()
    return profile


class ReadmeChecks(TestCase):
    def test_banner_link_target_is_not_localized_for_parity(self):
        es = parse('<img src="assets/banner.svg" alt="Banner"><a href="assets/banner.svg">Download</a>')
        en = parse('<img src="assets/banner.en.svg" alt="Banner"><a href="assets/banner.svg">Download</a>')
        changed = parse('<img src="assets/banner.en.svg" alt="Banner"><a href="assets/banner.en.svg">Download</a>')
        self.assertEqual(comparable_structure(es, "es"), comparable_structure(en, "en"))
        self.assertNotEqual(comparable_structure(es, "es"), comparable_structure(changed, "en"))
        self.assertFalse(checks(es, "en")["Uses the localized banner"])

    def test_github_banner_wrapper_is_not_an_authored_link(self):
        image = '<img src="assets/banner.en.svg" alt="Banner">'
        generated = '<a href="assets/banner.en.svg" target="_blank" rel="noopener noreferrer">' + image + '</a>'
        authored = '<a href="assets/banner.en.svg">' + image + '</a>'
        self.assertEqual(parse(generated, github=True).structure, parse(image).structure)
        self.assertIn(("a", "assets/banner.en.svg"), parse(authored, github=True).structure)
        self.assertIn(("a", "assets/banner.en.svg"), parse(generated).structure)

    def test_offline_autolinks_affect_parity(self):
        with TemporaryDirectory() as directory:
            readme = Path(directory) / "README.md"
            readme.write_text("# Profile\n\nNo links here.\n")
            baseline = parse(render_readme(readme, github=False))
            cases = {
                "https://example.org/a": "https://example.org/a",
                "http://example.org/b": "http://example.org/b",
                "www.example.org": "http://www.example.org",
                "<https://example.org/c>": "https://example.org/c",
            }
            for text, href in cases.items():
                with self.subTest(text=text):
                    readme.write_text(f"# Profile\n\n{text}\n")
                    changed = parse(render_readme(readme, github=False))
                    self.assertIn(("a", href), changed.structure)
                    self.assertNotEqual(comparable_structure(baseline, "es"), comparable_structure(changed, "en"))
                    self.assertTrue(link_resolves(href))

            readme.write_text("# Profile\n\nexample.org and `https://example.org` are not links.\n")
            self.assertEqual(parse(render_readme(readme, github=False)).links, [])
