"""Checks on the rendered TITAN website.

Each test builds the site into a temporary directory, so these run without
touching ``docs/``. They cover the launch requirements that are easiest to
break by editing content: every route exists, every link resolves, and
nothing private or placeholder-like reaches the public build.
"""

from __future__ import annotations

import base64
import gzip
import json
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import pytest

import build

# Public URL paths (relative to the site root) that must exist.
EXPECTED_ROUTES = (
    "",
    "news/",
    "members/",
    "projects/",
    "publications/",
    "join/",
    "contact/",
    "approaches/",
    "resources/",
)

# Strings that would indicate internal build material leaking into public
# pages: the handoff document, source applications, config field names or
# preview-only notices.
PRIVATE_MARKERS = (
    "Part B",
    "handoff",
    "proposal",
    ".docx",
    "contact_email",
    "site.toml",
    "Preview",
)


class LinkCollector(HTMLParser):
    """Collect every href and src attribute value from an HTML document."""

    def __init__(self) -> None:
        super().__init__()
        self.targets: list[str] = []
        self.h1_count = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Record link targets and count top-level headings.

        Parameters
        ----------
        tag : str
            Lower-case tag name.
        attrs : list[tuple[str, str | None]]
            Attribute name and value pairs for the tag.
        """
        if tag == "h1":
            self.h1_count += 1
        for name, value in attrs:
            if name in ("href", "src") and value is not None:
                self.targets.append(value)


class IdCollector(HTMLParser):
    """Collect every id attribute value from an HTML document."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Record the element's id, if it has one.

        Parameters
        ----------
        tag : str
            Lower-case tag name.
        attrs : list[tuple[str, str | None]]
            Attribute name and value pairs for the tag.
        """
        for name, value in attrs:
            if name == "id" and value is not None:
                self.ids.add(value)


def page_ids(path: Path) -> set[str]:
    """Return the set of element ids on one rendered page.

    Parameters
    ----------
    path : Path
        Path of a rendered ``index.html``.

    Returns
    -------
    set[str]
        Every id attribute value on the page.
    """
    collector = IdCollector()
    collector.feed(path.read_text(encoding="utf-8"))
    return collector.ids


def parse_page(path: Path) -> LinkCollector:
    """Parse one rendered page.

    Parameters
    ----------
    path : Path
        Path of a rendered ``index.html``.

    Returns
    -------
    LinkCollector
        Parser holding the page's link targets and ``<h1>`` count.
    """
    collector = LinkCollector()
    collector.feed(path.read_text(encoding="utf-8"))
    return collector


@pytest.fixture(scope="module")
def public_site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the public site once for all tests in this module."""
    output_dir = tmp_path_factory.mktemp("public")
    build.render_site(output_dir, preview=False)
    return output_dir


@pytest.fixture(scope="module")
def preview_site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the preview site once for all tests in this module."""
    output_dir = tmp_path_factory.mktemp("preview")
    build.render_site(output_dir, preview=True)
    return output_dir


def rendered_pages(site_dir: Path) -> list[Path]:
    """Return every rendered HTML page under a site directory."""
    pages = sorted(site_dir.rglob("index.html"))
    assert pages, f"No pages were rendered into {site_dir}"
    return pages


def test_every_route_is_rendered(public_site: Path) -> None:
    for route in EXPECTED_ROUTES:
        assert (public_site / route / "index.html").is_file(), f"Missing route /{route}"


def test_each_page_has_exactly_one_h1(public_site: Path) -> None:
    for page in rendered_pages(public_site):
        assert parse_page(page).h1_count == 1, f"{page} should have one <h1>"


def test_internal_links_resolve_to_files(public_site: Path) -> None:
    for page in rendered_pages(public_site):
        for target in parse_page(page).targets:
            if target.startswith(("https://", "http://", "mailto:")):
                continue
            resolved = (page.parent / target.split("#")[0]).resolve()
            if target.split("#")[0].endswith("/") or resolved.is_dir():
                resolved = resolved / "index.html"
            assert resolved.is_file(), f"{page}: link {target!r} does not resolve"


def test_section_links_land_on_an_existing_section(public_site: Path) -> None:
    # Buttons such as "join#collaborate" must point at an id that exists on
    # the target page, or the browser silently lands at the top instead.
    for page in rendered_pages(public_site):
        for target in parse_page(page).targets:
            if target.startswith(("https://", "http://", "mailto:")) or "#" not in target:
                continue
            path_part, fragment = target.split("#", 1)
            target_page = (page.parent / path_part).resolve() if path_part else page
            if target_page.is_dir():
                target_page = target_page / "index.html"
            assert fragment in page_ids(target_page), (
                f"{page}: link {target!r} has no matching id on {target_page}"
            )


def test_no_placeholder_links(public_site: Path) -> None:
    for page in rendered_pages(public_site):
        for target in parse_page(page).targets:
            assert target not in ("", "#"), f"{page}: placeholder link {target!r}"


def test_public_build_contains_no_private_material(public_site: Path) -> None:
    for path in public_site.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            for marker in PRIVATE_MARKERS:
                assert marker not in text, f"{path} contains private marker {marker!r}"


def test_no_contact_action_without_configured_address(public_site: Path) -> None:
    for page in rendered_pages(public_site):
        assert "mailto:" not in page.read_text(encoding="utf-8"), f"{page} has a mailto link"


def test_public_build_asks_not_to_be_indexed_until_launch(public_site: Path) -> None:
    home = (public_site / "index.html").read_text(encoding="utf-8")
    assert '<meta name="robots" content="noindex, nofollow">' in home


def test_preview_build_flags_missing_contact(preview_site: Path) -> None:
    contact = (preview_site / "contact" / "index.html").read_text(encoding="utf-8")
    assert "Preview only" in contact
    assert "mailto:" not in contact


def test_preview_links_open_from_disk(preview_site: Path) -> None:
    # Opened straight from disk, a link to a folder shows a file listing, so
    # every internal preview link has to name an actual file.
    for page in rendered_pages(preview_site):
        for target in parse_page(page).targets:
            if target.startswith(("https://", "http://", "mailto:", "#")):
                continue
            resolved = (page.parent / target.split("#")[0]).resolve()
            assert resolved.is_file(), f"{page}: link {target!r} is not a file"


def test_preview_zip_holds_launcher_and_site(tmp_path: Path) -> None:
    zip_path = tmp_path / "preview.zip"
    build.write_preview_zip(zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        launcher = archive.read(f"{build.PACKAGE_FOLDER_NAME}/{build.PACKAGE_LAUNCHER_NAME}")

    site_root = f"{build.PACKAGE_FOLDER_NAME}/{build.PACKAGE_SITE_SUBDIR}"
    for route in EXPECTED_ROUTES:
        assert f"{site_root}/{route}index.html" in names, f"Zip is missing /{route}"
    assert f"{site_root}/assets/site.css" in names
    assert b'url=site/index.html"' in launcher


def test_offline_preview_packs_every_page_and_the_animation(tmp_path: Path) -> None:
    html_path = tmp_path / "preview.html"
    build.write_offline_preview(html_path)
    html = html_path.read_text(encoding="utf-8")
    assert build.OFFLINE_PAYLOAD_PLACEHOLDER not in html

    # Unpack the payload the same way the loader does in the browser.
    start = html.index('<script id="site-files" type="application/octet-stream">')
    start = html.index(">", start) + 1
    end = html.index("</script>", start)
    files = json.loads(gzip.decompress(base64.b64decode(html[start:end])))

    for route in EXPECTED_ROUTES:
        assert f"{route}index.html" in files, f"Single-file preview is missing /{route}"
    assert "assets/molecular/main.js" in files
    assert "assets/molecular/models/reg-pack.json" in files


def test_unknown_link_target_fails_loudly() -> None:
    resolve = build.make_link_resolver("../", {"home", "aims"})
    assert resolve("aims") == "../aims/"
    assert resolve("home") == "../"
    with pytest.raises(ValueError):
        resolve("not-a-page")


def test_section_links_keep_their_fragment() -> None:
    resolve = build.make_link_resolver("../", {"home", "join"})
    assert resolve("join#collaborate") == "../join/#collaborate"
    assert resolve("home#biology") == "../#biology"
    explicit = build.make_link_resolver("../", {"home", "join"}, explicit_index=True)
    assert explicit("join#collaborate") == "../join/index.html#collaborate"
    with pytest.raises(ValueError):
        resolve("join#")
    with pytest.raises(ValueError):
        resolve("not-a-page#section")
