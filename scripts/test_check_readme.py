from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from check_readme import Profile, comparable_structure, link_resolves, render_readme


def parse(html):
    profile = Profile()
    profile.feed(html)
    profile.close()
    return profile


class ReadmeChecks(TestCase):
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
