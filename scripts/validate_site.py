#!/usr/bin/env python3
"""Validate localized routes, SEO metadata, fragments, and local assets."""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ElementTree
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


SITE_URL = "https://chrystianmelo.github.io"
EXPECTED_PAGES = {
    Path("index.html"): {
        "lang": "en",
        "canonical": f"{SITE_URL}/",
        "alternates": {
            "en": f"{SITE_URL}/",
            "pt-BR": f"{SITE_URL}/pt-br/",
            "x-default": f"{SITE_URL}/",
        },
    },
    Path("events.html"): {
        "lang": "en",
        "canonical": f"{SITE_URL}/events.html",
        "alternates": {
            "en": f"{SITE_URL}/events.html",
            "pt-BR": f"{SITE_URL}/pt-br/events.html",
            "x-default": f"{SITE_URL}/events.html",
        },
    },
    Path("pt-br/index.html"): {
        "lang": "pt-BR",
        "canonical": f"{SITE_URL}/pt-br/",
        "alternates": {
            "en": f"{SITE_URL}/",
            "pt-BR": f"{SITE_URL}/pt-br/",
            "x-default": f"{SITE_URL}/",
        },
    },
    Path("pt-br/events.html"): {
        "lang": "pt-BR",
        "canonical": f"{SITE_URL}/pt-br/events.html",
        "alternates": {
            "en": f"{SITE_URL}/events.html",
            "pt-BR": f"{SITE_URL}/pt-br/events.html",
            "x-default": f"{SITE_URL}/events.html",
        },
    },
}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.ids: set[str] = set()
        self.references: list[tuple[str, str]] = []
        self.canonical: str | None = None
        self.alternates: dict[str, str] = {}
        self.language_links: set[str] = set()
        self.scripts: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag == "html":
            self.html_lang = attributes.get("lang")
        if element_id := attributes.get("id"):
            self.ids.add(element_id)

        for attribute in ("href", "src"):
            if value := attributes.get(attribute):
                self.references.append((tag, value))

        if tag == "link":
            relations = set(attributes.get("rel", "").split())
            if "canonical" in relations:
                self.canonical = attributes.get("href")
            if "alternate" in relations and attributes.get("hreflang"):
                self.alternates[attributes["hreflang"]] = attributes.get("href", "")

        if tag == "a" and attributes.get("data-language"):
            self.language_links.add(attributes["data-language"])
        if tag == "script" and attributes.get("src"):
            self.scripts.add(attributes["src"])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_dir", nargs="?", default="dist")
    parser.add_argument(
        "--allow-missing-cv",
        action="store_true",
        help="Permit a local build without the CI-generated CV PDFs.",
    )
    return parser.parse_args()


def resolve_reference(site_dir: Path, page: Path, reference: str) -> tuple[Path, str] | None:
    parsed = urlsplit(reference)
    if parsed.scheme or parsed.netloc or reference.startswith(("mailto:", "tel:")):
        return None

    raw_path = unquote(parsed.path)
    if raw_path.startswith("/"):
        target = site_dir / raw_path.lstrip("/")
    elif raw_path:
        target = site_dir / page.parent / raw_path
    else:
        target = site_dir / page

    if raw_path.endswith("/") or target.is_dir():
        target /= "index.html"
    return target.resolve(), parsed.fragment


def validate() -> list[str]:
    args = parse_args()
    site_dir = Path(args.site_dir).resolve()
    errors: list[str] = []
    parsed_pages: dict[Path, PageParser] = {}

    for page, expected in EXPECTED_PAGES.items():
        path = site_dir / page
        if not path.is_file():
            errors.append(f"Missing generated page: {page.as_posix()}")
            continue

        source = path.read_text(encoding="utf-8")
        if "{{" in source or "{%" in source:
            errors.append(f"Unrendered Jinja syntax in {page.as_posix()}")
        parser = PageParser()
        parser.feed(source)
        parsed_pages[page] = parser

        if parser.html_lang != expected["lang"]:
            errors.append(
                f"Wrong lang in {page.as_posix()}: {parser.html_lang!r} != {expected['lang']!r}"
            )
        if parser.canonical != expected["canonical"]:
            errors.append(
                f"Wrong canonical in {page.as_posix()}: {parser.canonical!r} != {expected['canonical']!r}"
            )
        if parser.alternates != expected["alternates"]:
            errors.append(f"Wrong hreflang links in {page.as_posix()}: {parser.alternates}")
        if parser.language_links != {"en", "pt-BR"}:
            errors.append(f"Incomplete language selector in {page.as_posix()}")

    root_index = parsed_pages.get(Path("index.html"))
    if root_index and "language-redirect.js" not in root_index.scripts:
        errors.append("The root page does not load automatic language detection")
    for page, parser in list(parsed_pages.items()):
        if page != Path("index.html") and any(
            script.endswith("language-redirect.js") for script in parser.scripts
        ):
            errors.append(f"Automatic language detection must not run on {page.as_posix()}")

    for page, parser in parsed_pages.items():
        for tag, reference in parser.references:
            resolved = resolve_reference(site_dir, page, reference)
            if resolved is None:
                continue
            target, fragment = resolved
            if not target.exists():
                relative_target = target.relative_to(site_dir).as_posix()
                if args.allow_missing_cv and relative_target in {"cv-en.pdf", "cv-pt-br.pdf"}:
                    continue
                errors.append(
                    f"Broken local reference in {page.as_posix()} ({tag}): {reference}"
                )
                continue

            if fragment and target.suffix.lower() in {"", ".html"}:
                try:
                    target_page = target.relative_to(site_dir)
                except ValueError:
                    continue
                target_parser = parsed_pages.get(target_page)
                if target_parser is None:
                    target_parser = PageParser()
                    target_parser.feed(target.read_text(encoding="utf-8"))
                    parsed_pages[target_page] = target_parser
                if fragment not in target_parser.ids:
                    errors.append(
                        f"Missing fragment #{fragment} referenced by {page.as_posix()}"
                    )

    sitemap_path = site_dir / "sitemap.xml"
    if not sitemap_path.is_file():
        errors.append("Missing sitemap.xml")
    else:
        namespace = {
            "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
            "xhtml": "http://www.w3.org/1999/xhtml",
        }
        root = ElementTree.parse(sitemap_path).getroot()
        locations = {element.text for element in root.findall("s:url/s:loc", namespace)}
        expected_locations = {
            details["canonical"] for details in EXPECTED_PAGES.values()
        }
        if locations != expected_locations:
            errors.append(f"Sitemap URLs differ: {sorted(locations)}")
        expected_by_location = {
            details["canonical"]: details["alternates"]
            for details in EXPECTED_PAGES.values()
        }
        for url in root.findall("s:url", namespace):
            location = url.findtext("s:loc", namespaces=namespace)
            alternates = {
                link.attrib.get("hreflang", ""): link.attrib.get("href", "")
                for link in url.findall("xhtml:link", namespace)
            }
            if location in expected_by_location and alternates != expected_by_location[location]:
                errors.append(f"Sitemap hreflang links differ for {location}: {alternates}")

    robots_path = site_dir / "robots.txt"
    if not robots_path.is_file() or f"{SITE_URL}/sitemap.xml" not in robots_path.read_text(
        encoding="utf-8"
    ):
        errors.append("robots.txt does not advertise the sitemap")

    return errors


def main() -> int:
    errors = validate()
    if errors:
        print("Site validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print("Validated 4 localized pages, SEO links, fragments, assets, and sitemap.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
