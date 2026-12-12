"""Check README structure: gh api markdown --input PAYLOAD | python3 scripts/check_readme.py."""

import sys
from html.parser import HTMLParser
from pathlib import Path


class Profile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = None
        self.sections = {"es": [], "en": []}
        self.levels = []
        self.images = []
        self.links = []
        self.current_link = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag in {"div", "details"} and attrs.get("lang") in self.sections:
            self.language = attrs["lang"]
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.levels.append(int(tag[1]))
        if tag == "img":
            src = attrs.get("data-canonical-src", attrs.get("src", ""))
            self.images.append((src, attrs.get("alt", "").strip()))
        if tag == "a" and "href" in attrs:
            self.current_link = (attrs["href"], [])
        if self.language and tag in {"h2", "h3", "h4", "table", "tr", "th", "img", "a"}:
            if tag == "img":
                self.sections[self.language].append((tag, src))
            elif tag == "a" and "href" in attrs:
                self.sections[self.language].append((tag, attrs["href"]))
            else:
                self.sections[self.language].append((tag, attrs.get("scope")))

    def handle_data(self, data):
        if self.current_link:
            self.current_link[1].append(data)

    def handle_endtag(self, tag):
        if tag in {"div", "details"}:
            self.language = None
        if tag == "a" and self.current_link:
            href, text = self.current_link
            self.links.append((href, "".join(text).strip().casefold()))
            self.current_link = None


def main():
    profile = Profile()
    profile.feed(sys.stdin.read())
    es, en = profile.sections.values()
    root = Path(__file__).resolve().parents[1]
    checks = {
        "Ordered ES/EN links, images, headings and tables match": bool(es) and es == en,
        "One H1; no skipped heading levels": profile.levels[:1] == [1]
        and profile.levels.count(1) == 1
        and all(b <= a + 1 for a, b in zip(profile.levels, profile.levels[1:])),
        "Every image has alt text and local assets exist": bool(profile.images)
        and all(alt and (not src.startswith("assets/") or (root / src).is_file())
                for src, alt in profile.images),
        "Each project table has two column headers": bool(es)
        and es.count(("th", "col")) == 2 * es.count(("table", None))
        and es.count(("table", None)) > 0,
        "Project links use descriptive labels": not any(
            label in {"demo", "código", "code", "resultados", "results"}
            for _, label in profile.links
        ),
    }
    for title, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}: {title}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
