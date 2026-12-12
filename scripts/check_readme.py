"""Render and check the three profile READMEs offline, or with GitHub using --github."""

import argparse
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LOCALES = {
    "es": ("README.md", "Español", "ciencia de datos", "científica de datos", "aprendizaje por refuerzo profundo"),
    "en": ("README.en.md", "English", "data science", "data scientist", "deep reinforcement learning"),
    "pt": ("README.pt.md", "Português", "ciência de dados", "cientista de dados", "aprendizado por reforço profundo"),
}
HEADINGS = {f"h{level}" for level in range(1, 7)}
GENERIC_LABELS = {"demo", "demonstração", "código", "code", "source code", "código-fonte", "resultados", "results"}
BANNERS = {"es": "assets/banner.svg", "en": "assets/banner.en.svg", "pt": "assets/banner.pt.svg"}


class Profile(HTMLParser):
    def __init__(self, github=False):
        super().__init__()
        self.github = github
        self.first_tag = None
        self.in_bar = False
        self.bar = []
        self.bar_item = None
        self.language = None
        self.content_languages = set()
        self.structure = []
        self.levels = []
        self.images = []
        self.links = []
        self.link = None
        self.generated_banner_anchor = False
        self.table_headers = []
        self.title = ""
        self.intro = ""
        self.paragraph = None
        self.in_title = False

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if self.first_tag is None:
            self.first_tag = tag
            self.in_bar = tag == "p" and attrs.get("align") == "center"
        if self.in_bar:
            if tag in {"a", "strong"}:
                self.bar_item = (tag, attrs.get("lang"), attrs.get("href"), attrs.get("hreflang"), [])
            return

        if tag == "div":
            self.language = attrs.get("lang")
        if tag in HEADINGS | {"p", "img", "a", "table"}:
            self.content_languages.add(self.language)
        if tag in HEADINGS:
            self.levels.append(int(tag[1]))
        if tag == "h1":
            self.in_title = True
        if tag == "p":
            self.paragraph = []
        if tag == "table":
            self.table_headers.append([])
        if tag == "th" and self.table_headers:
            self.table_headers[-1].append(attrs.get("scope"))
        if tag in HEADINGS | {"table", "tr", "th", "td"}:
            self.structure.append((tag, attrs.get("scope")))
        if tag == "img":
            src = attrs.get("data-canonical-src", attrs.get("src", ""))
            alt = attrs.get("alt", "").strip()
            if self.link and self.generated_banner_anchor and self.structure[-1] == ("a", src):
                self.structure.pop()
                self.link = None
            self.images.append((src, alt))
            self.structure.append((tag, src))
            if self.link:
                self.link[1].append(alt)
        if tag == "a":
            href = attrs.get("href", "")
            self.generated_banner_anchor = (
                self.github and href in BANNERS.values()
                and attrs.get("target") == "_blank" and attrs.get("rel") == "noopener noreferrer"
            )
            self.link = (href, [])
            self.structure.append((tag, href))

    def handle_data(self, data):
        if self.in_bar:
            if self.bar_item:
                self.bar_item[-1].append(data)
            return
        if self.in_title:
            self.title += data
        if self.paragraph is not None:
            self.paragraph.append(data)
        if self.link:
            self.link[1].append(data)

    def handle_endtag(self, tag):
        if self.in_bar:
            if self.bar_item and tag == self.bar_item[0]:
                kind, lang, href, hreflang, text = self.bar_item
                self.bar.append((kind, lang, href, hreflang, "".join(text).strip()))
                self.bar_item = None
            if tag == "p":
                self.in_bar = False
            return
        if tag == "div":
            self.language = None
        if tag == "h1":
            self.in_title = False
        if tag == "p" and self.paragraph is not None:
            if not self.intro:
                self.intro = "".join(self.paragraph).strip()
            self.paragraph = None
        if tag == "a" and self.link:
            href, parts = self.link
            self.links.append((href, " ".join("".join(parts).casefold().split())))
            self.link = None


def link_resolves(url):
    target = urlsplit(url)
    if target.scheme in {"http", "https"}:
        return bool(target.hostname)
    if target.scheme == "mailto":
        return "@" in target.path
    if target.scheme or target.netloc or not target.path:
        return False
    path = (ROOT / unquote(target.path)).resolve()
    return path.is_relative_to(ROOT) and path.is_file()


def checks(profile, locale):
    _, _, title_term, intro_term, research_term = LOCALES[locale]
    expected_bar = [
        ("strong", code, None, None, name) if code == locale else ("a", code, path, code, name)
        for code, (path, name, *_) in LOCALES.items()
    ]
    title = profile.title.casefold()
    intro = profile.intro.casefold()
    return {
        "Language bar first; current language and reciprocal links correct":
            profile.bar == expected_bar and all(link_resolves(item[2]) for item in profile.bar if item[2]),
        "Correct content language; one H1; no skipped heading levels":
            profile.content_languages == {locale}
            and profile.levels[:1] == [1] and profile.levels.count(1) == 1
            and all(b <= a + 1 for a, b in zip(profile.levels, profile.levels[1:])),
        "All images have alt text and image paths resolve":
            bool(profile.images) and all(alt and link_resolves(src) for src, alt in profile.images),
        "Uses the localized banner":
            [src for src, _ in profile.images if src in BANNERS.values()] == [BANNERS[locale]],
        "Each project table has two column headers":
            bool(profile.table_headers) and all(scopes == ["col", "col"] for scopes in profile.table_headers),
        "Links are descriptive and local targets resolve":
            bool(profile.links) and all(label and label not in GENERIC_LABELS and link_resolves(href)
                                        for href, label in profile.links),
        "SEO title and intro contain localized profile keywords":
            all(term in title for term in ("sol salas", title_term, "webxr"))
            and all(term in intro for term in (intro_term, research_term, "webxr", "jujuy", "argentina")),
    }


def comparable_structure(profile, locale):
    return [
        (tag, BANNERS["es"] if tag == "img" and value == BANNERS[locale] else value)
        for tag, value in profile.structure
    ]


def render_readme(path, github):
    text = path.read_text(encoding="utf-8")
    if not github:
        from cmarkgfm import Options, github_flavored_markdown_to_html

        return github_flavored_markdown_to_html(text, options=Options.CMARK_OPT_UNSAFE)
    payload = json.dumps({"text": text, "mode": "gfm"})
    return subprocess.check_output(["gh", "api", "markdown", "--input", "-"], input=payload, text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github", action="store_true", help="render with the GitHub API instead of locally")
    parser.add_argument("--render-dir", type=Path, help="also save rendered HTML to an existing directory")
    args = parser.parse_args()
    profiles = {}
    results = {}
    for locale, (filename, *_) in LOCALES.items():
        html = render_readme(ROOT / filename, args.github)
        if args.render_dir:
            (args.render_dir / f"i18n-{locale}-gfm.html").write_text(html, encoding="utf-8")
        profile = Profile(github=args.github)
        profile.feed(html)
        profile.close()
        profiles[locale] = profile
        results.update((f"{filename}: {title}", passed) for title, passed in checks(profile, locale).items())
    reference = comparable_structure(profiles["es"], "es")
    results["Ordered content links, images, headings and tables match across ES/EN/PT"] = (
        bool(reference) and all(
            comparable_structure(profile, locale) == reference for locale, profile in profiles.items()
        )
    )
    for title, passed in results.items():
        print(f"{'PASS' if passed else 'FAIL'}: {title}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
