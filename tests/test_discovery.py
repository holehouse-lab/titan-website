"""Checks that search engines and AI tools can find and understand the site.

They build the site into a temporary directory, like the tests in
``test_build.py``, and look at robots.txt, sitemap.xml, llms.txt and the
machine-readable parts of each page.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.robotparser import RobotFileParser

import pytest

import build

SITE_URL = "https://titan.science"
SITEMAP_LOC_TAG = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
CRAWLERS = ("Googlebot", "bingbot", "GPTBot", "ClaudeBot", "PerplexityBot")
PEOPLE_COUNT = 6


@pytest.fixture(scope="module")
def public_site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the public site once for all tests in this module."""
    output_dir = tmp_path_factory.mktemp("public")
    build.render_site(output_dir, preview=False)
    return output_dir


def file_for(url: str, site_dir: Path) -> Path:
    """Return the built file that a full titan.science address serves."""
    path = site_dir / url.removeprefix(SITE_URL).partition("#")[0].strip("/")
    return path / "index.html" if path.is_dir() else path


def structured_data(page: Path) -> list[dict[str, Any]]:
    """Return the JSON-LD nodes embedded in a built page."""
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>', page.read_text("utf-8"), re.S
    )
    assert match, f"{page} has no structured data"
    nodes: list[dict[str, Any]] = json.loads(match.group(1))["@graph"]
    return nodes


def test_sitemap_lists_every_page_under_its_canonical_address(public_site: Path) -> None:
    urls = [node.text or "" for node in ET.parse(public_site / "sitemap.xml").iter(SITEMAP_LOC_TAG)]
    listed_pages = {file_for(url, public_site) for url in urls}
    assert listed_pages == set(public_site.rglob("index.html"))
    for url in urls:
        html = file_for(url, public_site).read_text(encoding="utf-8")
        assert f'<link rel="canonical" href="{url}">' in html
        assert "noindex" not in html


def test_robots_lets_crawlers_in_and_names_the_sitemap(public_site: Path) -> None:
    robots = RobotFileParser()
    robots.parse((public_site / "robots.txt").read_text(encoding="utf-8").splitlines())
    for crawler in CRAWLERS:
        assert robots.can_fetch(crawler, f"{SITE_URL}/members/")
    assert robots.site_maps() == [f"{SITE_URL}/sitemap.xml"]


def test_llms_guide_links_resolve(public_site: Path) -> None:
    guide = (public_site / "llms.txt").read_text(encoding="utf-8")
    site_links = re.findall(rf"\]\(({re.escape(SITE_URL)}[^)]*)\)", guide)
    assert site_links
    for link in site_links:
        page = file_for(link, public_site)
        assert page.is_file(), f"llms.txt link {link} does not resolve"
        fragment = link.partition("#")[2]
        if fragment:
            assert f'id="{fragment}"' in page.read_text(encoding="utf-8"), link


def test_llms_guide_marks_every_planned_resource(public_site: Path) -> None:
    # An AI tool must not tell people that an unreleased resource is available.
    guide = (public_site / "llms.txt").read_text(encoding="utf-8")
    for resource in build.load_toml(build.CONTENT_DIR / "resources.toml")["resources"]:
        label = "Planned" if resource["status"] == "planned" else "Available"
        assert re.search(rf"- \[{re.escape(resource['name'])}\]\([^)]*\): {label}\.", guide)


def test_structured_data_describes_the_center_and_its_people(public_site: Path) -> None:
    home_types = [node["@type"] for node in structured_data(public_site / "index.html")]
    assert home_types == ["ResearchOrganization", "WebSite"]

    people = [
        node
        for node in structured_data(public_site / "members" / "index.html")
        if node["@type"] == "Person"
    ]
    assert len(people) == PEOPLE_COUNT
    for person in people:
        assert file_for(person["image"], public_site).is_file()


def test_preview_copy_stays_out_of_search(tmp_path: Path) -> None:
    build.render_site(tmp_path, preview=True)
    for page in tmp_path.rglob("index.html"):
        html = page.read_text(encoding="utf-8")
        assert '<meta name="robots" content="noindex, nofollow">' in html
        assert 'rel="canonical"' not in html
    for filename in build.DISCOVERY_FILENAMES:
        assert not (tmp_path / filename).exists()


def test_postdoc_ad_is_linked_and_published(public_site: Path) -> None:
    join = (public_site / "join" / "index.html").read_text(encoding="utf-8")
    links = re.findall(r'href="([^"]+\.pdf)"', join)
    assert links, "The Join us page links to no PDF"
    for link in links:
        assert (public_site / "join" / link).resolve().is_file(), link
    guide = (public_site / "llms.txt").read_text(encoding="utf-8")
    assert re.search(rf"\]\({re.escape(SITE_URL)}/assets/docs/[^)]+\.pdf\)", guide)


def test_link_to_a_missing_file_stops_the_build() -> None:
    resolve = build.make_link_resolver("../", {"home"}, asset=build.make_asset_resolver("../"))
    with pytest.raises(FileNotFoundError):
        resolve("asset:docs/not-a-real-file.pdf")


@pytest.mark.parametrize("site_url", ["http://titan.science", "https://titan.science/"])
def test_malformed_site_address_stops_the_build(site_url: str) -> None:
    with pytest.raises(ValueError):
        build.make_public_url_resolver(site_url)
