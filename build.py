#!/usr/bin/env python3
"""Build the localized static portfolio into a deployable directory."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape


ROOT = Path(__file__).resolve().parent
TEMPLATES_DIR = ROOT / "templates"
LOCALES_DIR = ROOT / "locales"
STATIC_FILES = (
    "favicon.svg",
    "language-redirect.js",
    "preview.png",
    "scripts.js",
    "styles.css",
)
STATIC_DIRECTORIES = ("Certificados",)
LOCALE_FILES = {
    "en": LOCALES_DIR / "en.json",
    "pt-BR": LOCALES_DIR / "pt-BR.json",
}
PAGE_PATHS = {
    "home": {"en": "/", "pt-BR": "/pt-br/"},
    "events": {"en": "/events.html", "pt-BR": "/pt-br/events.html"},
}
DEFAULT_LOCALE = "en"
ROUTES = (
    {
        "page_key": "home",
        "template": "index.html",
        "locale": "en",
        "output": "index.html",
        "asset_prefix": "",
        "auto_detect_language": True,
        "preserve_hash": True,
    },
    {
        "page_key": "events",
        "template": "events.html",
        "locale": "en",
        "output": "events.html",
        "asset_prefix": "",
        "auto_detect_language": False,
        "preserve_hash": False,
    },
    {
        "page_key": "home",
        "template": "index.html",
        "locale": "pt-BR",
        "output": "pt-br/index.html",
        "asset_prefix": "../",
        "auto_detect_language": False,
        "preserve_hash": True,
    },
    {
        "page_key": "events",
        "template": "events.html",
        "locale": "pt-BR",
        "output": "pt-br/events.html",
        "asset_prefix": "../",
        "auto_detect_language": False,
        "preserve_hash": False,
    },
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        default="dist",
        help="Build output directory, relative to the repository root (default: dist).",
    )
    parser.add_argument(
        "--documents-dir",
        default="documents",
        help="Optional directory containing generated PDFs to copy to the site root.",
    )
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def validate_translation_shape(reference: Any, candidate: Any, path: str = "root") -> None:
    if isinstance(reference, dict):
        if not isinstance(candidate, dict):
            raise ValueError(f"Translation type mismatch at {path}")
        missing = reference.keys() - candidate.keys()
        extra = candidate.keys() - reference.keys()
        if missing or extra:
            raise ValueError(
                f"Translation keys differ at {path}: missing={sorted(missing)}, extra={sorted(extra)}"
            )
        for key in reference:
            validate_translation_shape(reference[key], candidate[key], f"{path}.{key}")
        return

    if isinstance(reference, list):
        if not isinstance(candidate, list) or len(reference) != len(candidate):
            raise ValueError(f"Translation list mismatch at {path}")
        for index, value in enumerate(reference):
            validate_translation_shape(value, candidate[index], f"{path}[{index}]")
        return

    if type(reference) is not type(candidate):
        raise ValueError(f"Translation value type mismatch at {path}")


def validate_content_ids(site: dict[str, Any], translations: dict[str, dict[str, Any]]) -> None:
    mappings = (
        ("experiences", "experience"),
        ("projects", "projects"),
        ("education", "education"),
        ("certificates", "certifications"),
    )
    for data_key, translation_key in mappings:
        expected = {item["id"] for item in site[data_key]}
        for locale, content in translations.items():
            actual = set(content[translation_key]["entries"])
            if actual != expected:
                raise ValueError(
                    f"{locale} entries for {translation_key} do not match data IDs: "
                    f"expected={sorted(expected)}, actual={sorted(actual)}"
                )


def validate_languages(site: dict[str, Any], translations: dict[str, dict[str, Any]]) -> None:
    language_codes = [language["code"] for language in site["languages"]]
    if len(language_codes) != len(set(language_codes)):
        raise ValueError("Language codes in data/site.json must be unique")
    if set(language_codes) != set(translations):
        raise ValueError("Configured languages and locale files do not match")
    if DEFAULT_LOCALE not in language_codes:
        raise ValueError(f"Default locale is not configured: {DEFAULT_LOCALE}")
    for page_key, paths in PAGE_PATHS.items():
        if set(paths) != set(language_codes):
            raise ValueError(f"Language paths are incomplete for page: {page_key}")


def resolve_output_directory(value: str) -> Path:
    output = (ROOT / value).resolve()
    if output == ROOT or ROOT not in output.parents:
        raise ValueError("The output directory must be a child of the repository root")
    return output


def absolute_url(site_url: str, path: str) -> str:
    return f"{site_url.rstrip('/')}{path}"


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")


def copy_static_assets(output: Path, site: dict[str, Any]) -> None:
    for filename in STATIC_FILES:
        source = ROOT / filename
        if not source.is_file():
            raise FileNotFoundError(f"Static asset not found: {source}")
        shutil.copy2(source, output / filename)

    for directory in STATIC_DIRECTORIES:
        source = ROOT / directory
        if not source.is_dir():
            raise FileNotFoundError(f"Static directory not found: {source}")
        shutil.copytree(source, output / directory)

    for certificate in site["certificates"]:
        if not (output / certificate["file"]).is_file():
            raise FileNotFoundError(f"Certificate not found: {certificate['file']}")


def copy_generated_documents(output: Path, documents_dir: str) -> list[str]:
    source = (ROOT / documents_dir).resolve()
    if not source.is_dir():
        return []

    copied: list[str] = []
    for pdf in sorted(source.rglob("*.pdf")):
        destination = output / pdf.name
        if destination.exists():
            raise FileExistsError(f"Duplicate generated document name: {pdf.name}")
        shutil.copy2(pdf, destination)
        copied.append(pdf.name)
    return copied


def build() -> None:
    args = parse_args()
    output = resolve_output_directory(args.output_dir)
    site = load_json(ROOT / "data" / "site.json")
    translations = {locale: load_json(path) for locale, path in LOCALE_FILES.items()}

    for locale, content in translations.items():
        if locale != DEFAULT_LOCALE:
            validate_translation_shape(translations[DEFAULT_LOCALE], content)
    validate_languages(site, translations)
    validate_content_ids(site, translations)

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    environment = Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        autoescape=select_autoescape(("html", "xml")),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    site_url = site["site_url"]

    for route in ROUTES:
        page_key = route["page_key"]
        locale = route["locale"]
        paths = PAGE_PATHS[page_key]
        alternate_urls = {
            language: absolute_url(site_url, path) for language, path in paths.items()
        }
        context = {
            **route,
            "active_locale": locale,
            "alternate_urls": alternate_urls,
            "build_year": date.today().year,
            "canonical_url": alternate_urls[locale],
            "default_locale": DEFAULT_LOCALE,
            "events_url": PAGE_PATHS["events"][locale],
            "home_url": PAGE_PATHS["home"][locale],
            "languages": site["languages"],
            "language_urls": paths,
            "site": site,
            "t": translations[locale],
        }
        rendered = environment.get_template(route["template"]).render(**context)
        write_text(output / route["output"], rendered)

    redirect = environment.get_template("portfolio_redirect.html").render(
        site=site, t=translations["en"]
    )
    write_text(output / "portfolio.html", redirect)

    sitemap_pages = []
    for page_paths in PAGE_PATHS.values():
        alternates = {
            language: absolute_url(site_url, path) for language, path in page_paths.items()
        }
        for language in (item["code"] for item in site["languages"]):
            sitemap_pages.append({"loc": alternates[language], "alternates": alternates})
    sitemap = environment.get_template("sitemap.xml").render(
        default_locale=DEFAULT_LOCALE,
        languages=site["languages"],
        sitemap_pages=sitemap_pages,
    )
    write_text(output / "sitemap.xml", sitemap)

    robots = environment.get_template("robots.txt").render(site_url=site_url)
    write_text(output / "robots.txt", robots)
    write_text(output / ".nojekyll", "")

    copy_static_assets(output, site)
    documents = copy_generated_documents(output, args.documents_dir)

    generated_pages = ", ".join(route["output"] for route in ROUTES)
    print(f"Generated localized pages: {generated_pages}")
    if documents:
        print(f"Copied generated documents: {', '.join(documents)}")
    else:
        print(f"No generated PDFs found in {args.documents_dir}; document links require CI or a local LaTeX build.")
    print(f"Build complete: {output}")


if __name__ == "__main__":
    build()
