"""Build the static TITAN website.

The site is assembled from three separate pieces so that public copy can be
edited without touching the layout:

- ``content/`` holds all public text as TOML: ``site.toml`` for site-wide
  settings, navigation and the footer, plus one file per page.
- ``templates/`` holds the Jinja2 page layouts.
- ``static/`` holds the stylesheet and the small navigation script.

``python build.py`` renders every page into ``docs/``, which GitHub Pages
serves directly. ``python build.py --preview`` renders a private review copy
into ``_preview/`` that also flags unconfigured launch details (such as a
missing contact address) on the pages themselves. ``python build.py --zip``
packs that preview into a zip that reviewers can unzip and open by
double-clicking, with no web server, and ``python build.py --offline`` packs
it into a single HTML file that also plays the homepage animation when opened
from disk. The preview copy should never be published.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import shutil
import tempfile
import tomllib
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

PROJECT_DIR = Path(__file__).resolve().parent
CONTENT_DIR = PROJECT_DIR / "content"
TEMPLATE_DIR = PROJECT_DIR / "templates"
STATIC_DIR = PROJECT_DIR / "static"
PUBLIC_OUTPUT_DIR = PROJECT_DIR / "docs"
PREVIEW_OUTPUT_DIR = PROJECT_DIR / "_preview"

# Static files are copied to <output>/assets/ so every page can reach them.
ASSET_SUBDIR = "assets"

# The homepage renders to the site root; every other page to <slug>/index.html.
HOME_SLUG = "home"
NAV_GROUPS = ("primary", "none")

# Link targets that are passed through untouched rather than resolved as slugs.
EXTERNAL_PREFIXES = ("https://", "http://")
PASSTHROUGH_PREFIXES = (*EXTERNAL_PREFIXES, "mailto:")

# Content links starting with this point at a file in static/, for example
# "asset:docs/postdoc-ad.pdf", rather than at a page.
ASSET_LINK_PREFIX = "asset:"

# Files at the site root that tell search engines and AI tools what is here.
# Each is a template of the same name. robots.txt (RFC 9309) says who may
# visit, sitemap.xml (sitemaps.org) lists the pages, and llms.txt
# (llmstxt.org) sums up the site in Markdown for AI tools.
DISCOVERY_FILENAMES = ("robots.txt", "sitemap.xml", "llms.txt")
SCHEMA_CONTEXT = "https://schema.org"

# Shareable zip of the preview build. Unzipped, it is one folder holding a
# launcher page and a site/ folder, so reviewers see a single obvious file to
# double-click instead of a dozen page folders.
PACKAGE_ZIP_PATH = PROJECT_DIR / "TITAN-website-preview.zip"
PACKAGE_FOLDER_NAME = "TITAN website preview"
PACKAGE_SITE_SUBDIR = "site"
PACKAGE_LAUNCHER_NAME = "Open the TITAN website.html"
PACKAGE_LAUNCHER_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="0; url={PACKAGE_SITE_SUBDIR}/index.html">
  <title>TITAN website preview</title>
</head>
<body>
  <p><a href="{PACKAGE_SITE_SUBDIR}/index.html">Open the TITAN website preview</a></p>
</body>
</html>
"""

# Single-file preview. Browsers refuse to run JavaScript modules or load data
# files from pages opened straight from disk, so the zipped preview can't play
# the homepage animation. This file carries the whole preview build inside it
# and serves it to itself from memory, which works from disk.
OFFLINE_HTML_PATH = PROJECT_DIR / "TITAN-website-preview.html"
OFFLINE_TEXT_SUFFIXES = (".html", ".css", ".js", ".json", ".svg", ".txt")
OFFLINE_BINARY_SUFFIXES = (".png", ".webp", ".pdf")
OFFLINE_PAYLOAD_PLACEHOLDER = "__SITE_FILES__"
BYTES_PER_MB = 1_000_000

# The loader page for the single-file preview, adapted from the loader in the
# TITAN offline prototype site. The payload is base64 of a gzipped JSON object
# mapping each file's path to its text, or to base64 for images. The loader
# renders a page into a full-window iframe, swaps every local reference for a
# blob URL (rewriting module imports and CSS url() the same way), routes
# internal links through the URL hash and redirects fetch() calls for local
# files to their blobs.
OFFLINE_LOADER_HTML = """<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TITAN website preview</title>
<style>
  html, body { margin: 0; }
  iframe { position: fixed; inset: 0; width: 100%; height: 100%; border: 0; }
  #status { padding: 2rem; font: 1rem/1.5 system-ui, sans-serif; }
</style>
<p id="status" role="status">Opening the TITAN website preview&hellip;</p>
<iframe title="TITAN website preview" hidden></iframe>
<script id="site-files" type="application/octet-stream">__SITE_FILES__</script>
<script type="module">
  const frame = document.querySelector('iframe');
  const status = document.getElementById('status');
  // Stand-in origin for resolving relative references between bundled files.
  const localOrigin = 'https://titan.invalid';
  const blobURLs = new Map();
  const mimeTypes = {
    css: 'text/css', js: 'text/javascript', json: 'application/json', png: 'image/png',
    svg: 'image/svg+xml', txt: 'text/plain', webp: 'image/webp', pdf: 'application/pdf',
  };
  const binaryTypes = new Set(['png', 'webp', 'pdf']);
  const homePage = 'index.html';
  let files;
  let currentPage;

  function decodeBase64(value) {
    const text = atob(value.trim());
    const bytes = new Uint8Array(text.length);
    for (let i = 0; i < text.length; i++) bytes[i] = text.charCodeAt(i);
    return bytes;
  }

  function resolveLocal(reference, from = homePage) {
    return new URL(reference, localOrigin + '/' + from);
  }

  function pathFor(url) {
    return decodeURIComponent(url.pathname.slice(1));
  }

  // A blob URL for one bundled file, rewriting its own local references first.
  function assetURL(path) {
    if (blobURLs.has(path)) return blobURLs.get(path);
    if (!Object.hasOwn(files, path)) throw Error('Missing bundled file: ' + path);
    const type = path.slice(path.lastIndexOf('.') + 1);
    let content = files[path];
    if (binaryTypes.has(type)) content = decodeBase64(content);
    if (type === 'js') {
      content = content.replace(/(^import\\s+[^\\n;]+?\\bfrom\\s*)(["'])(\\.[^"']+)\\2/gm,
        (_, start, quote, reference) => start + quote + assetURL(pathFor(resolveLocal(reference, path))) + quote);
    }
    if (type === 'css') {
      content = content.replace(/url\\(\\s*(["']?)([^"')]+)\\1\\s*\\)/g, (match, _, reference) => {
        const url = resolveLocal(reference.trim(), path);
        return url.origin === localOrigin ? 'url("' + assetURL(pathFor(url)) + '")' : match;
      });
    }
    const url = URL.createObjectURL(new Blob([content], {type: mimeTypes[type]}));
    blobURLs.set(path, url);
    delete files[path];
    return url;
  }

  function pageURL(url) {
    const link = new URL(location.href);
    link.hash = pathFor(url) + url.hash;
    return link.href;
  }

  function localFile(reference, from) {
    const url = resolveLocal(reference, from);
    if (url.origin !== localOrigin) return reference;
    const path = pathFor(url);
    return path.endsWith('.html') ? pageURL(url) : assetURL(path) + url.hash;
  }

  function render(page) {
    // The temporary base keeps resources inert until their blob URLs are set.
    const source = files[page].replace(/<head\\b[^>]*>/i, '$&<base href="about:blank">');
    const doc = new DOMParser().parseFromString(source, 'text/html');
    for (const node of doc.querySelectorAll('[src], [href]')) {
      for (const name of ['src', 'href']) {
        if (!node.hasAttribute(name)) continue;
        const reference = node.getAttribute(name);
        const url = resolveLocal(reference, page);
        node.setAttribute(name, localFile(reference, page));
        if (node.tagName !== 'A' || name !== 'href') continue;
        if (url.origin === localOrigin && pathFor(url).endsWith('.html')) node.target = '_top';
        // A PDF would otherwise replace the page inside the preview's frame.
        if (url.origin === localOrigin && pathFor(url).endsWith('.pdf')) node.target = '_blank';
        if (url.protocol === 'https:' && url.origin !== localOrigin) {
          node.target = '_blank';
          node.rel = 'noopener';
        }
      }
    }
    doc.querySelector('base').remove();
    const bridge = doc.createElement('script');
    bridge.textContent = `
      const fetchResource = window.fetch.bind(window);
      window.fetch = (request, options) => fetchResource(
        typeof request === 'string' ? parent.siteAsset(request) : request, options);
    `;
    doc.head.prepend(bridge);
    document.title = doc.title;
    frame.srcdoc = '<!DOCTYPE html>' + doc.documentElement.outerHTML;
  }

  function route() {
    const [page, section = ''] = location.hash.slice(1).split('#', 2);
    return page.endsWith('.html') && Object.hasOwn(files, page)
      ? [page, section]
      : [homePage, page];
  }

  function scrollToSection() {
    const [, section] = route();
    if (section) frame.contentDocument.getElementById(decodeURIComponent(section))?.scrollIntoView();
    else frame.contentWindow.scrollTo(0, 0);
  }

  function navigate() {
    const [page] = route();
    if (page === currentPage) scrollToSection();
    else {
      currentPage = page;
      render(page);
    }
  }

  try {
    const payload = document.getElementById('site-files');
    const stream = new Blob([decodeBase64(payload.textContent)]).stream()
      .pipeThrough(new DecompressionStream('gzip'));
    payload.remove();
    files = await new Response(stream).json();
    window.siteAsset = reference => localFile(reference, currentPage);
    frame.addEventListener('load', () => {
      frame.hidden = false;
      status.hidden = true;
      scrollToSection();
      frame.contentDocument.addEventListener('click', event => {
        const link = event.target.closest('a');
        if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey
            || event.shiftKey || event.metaKey || event.altKey) return;
        const destination = new URL(link.href);
        if (destination.protocol === location.protocol && destination.pathname === location.pathname
            && destination.hash) {
          event.preventDefault();
          location.hash = destination.hash;
        }
      });
    });
    window.addEventListener('hashchange', navigate);
    navigate();
  } catch (error) {
    status.textContent = 'Could not open the TITAN website preview. Try opening this file in a current version of Chrome, Firefox, Safari or Edge.';
    console.error(error);
  }
</script>
</html>
"""


def load_toml(path: Path) -> dict[str, Any]:
    """Read one TOML content file.

    Parameters
    ----------
    path : Path
        Location of the TOML file.

    Returns
    -------
    dict[str, Any]
        The parsed file contents.

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    tomllib.TOMLDecodeError
        If the file is not valid TOML.
    """
    with path.open("rb") as handle:
        return tomllib.load(handle)


def page_output_path(slug: str, output_dir: Path) -> Path:
    """Return where a page's HTML is written.

    Each page gets its own directory with an ``index.html`` so that GitHub
    Pages serves it at a clean URL such as ``/aims/``.

    Parameters
    ----------
    slug : str
        Page slug from the registry in ``site.toml``.
    output_dir : Path
        Root of the rendered site.

    Returns
    -------
    Path
        Path of the page's ``index.html``.
    """
    if slug == HOME_SLUG:
        return output_dir / "index.html"
    return output_dir / slug / "index.html"


def root_prefix(slug: str) -> str:
    """Return the relative path from a page back to the site root.

    All links are relative so the site works both on a custom domain and
    under a GitHub Pages project path such as ``user.github.io/titan/``.

    Parameters
    ----------
    slug : str
        Page slug from the registry in ``site.toml``.

    Returns
    -------
    str
        ``""`` for the homepage and ``"../"`` for every other page, since all
        other pages sit exactly one directory below the root.
    """
    if slug == HOME_SLUG:
        return ""
    return "../"


def is_external(target: str) -> bool:
    """Report whether a link target points to another website.

    Parameters
    ----------
    target : str
        A page slug or a URL.

    Returns
    -------
    bool
        True for ``http://`` and ``https://`` URLs.
    """
    return target.startswith(EXTERNAL_PREFIXES)


def make_link_resolver(
    prefix: str,
    known_slugs: set[str],
    explicit_index: bool = False,
    asset: Callable[[str], str] | None = None,
) -> Callable[[str], str]:
    """Build the function templates use to turn link targets into hrefs.

    Content files refer to internal pages by slug (``"projects"``) rather than
    by path, so a page can move without editing every button that points to
    it. A slug may carry a fragment (``"join#collaborate"``) to link to one
    section of the page, and ``"asset:<path>"`` links to a file in ``static/``
    such as a PDF.

    Parameters
    ----------
    prefix : str
        Relative path from the page being rendered back to the site root.
    known_slugs : set[str]
        Every slug in the page registry.
    explicit_index : bool, optional
        If True, internal links name each page's ``index.html`` (``join/index.html``)
        instead of its folder (``join/``). A web server maps a folder to its
        ``index.html``, but a browser opening files straight from disk shows a
        folder listing instead, so builds meant to be opened that way need
        this. Defaults to False, which gives the clean URLs used on GitHub Pages.
    asset : Callable[[str], str] or None, optional
        Resolver from :func:`make_asset_resolver` for ``"asset:"`` links,
        which checks that the file exists. Without it, such links are an error.

    Returns
    -------
    Callable[[str], str]
        A function mapping a slug or URL to an href. URLs and ``mailto:``
        links pass through unchanged.
    """

    def resolve(target: str) -> str:
        if target.startswith(PASSTHROUGH_PREFIXES):
            return target
        if target.startswith(ASSET_LINK_PREFIX):
            if asset is None:
                raise ValueError(
                    f"Link target {target!r} names a file, but no asset resolver was given."
                )
            return asset(target.removeprefix(ASSET_LINK_PREFIX))
        slug, has_fragment, fragment = target.partition("#")
        if slug not in known_slugs:
            raise ValueError(
                f"Link target {target!r} is neither a page slug in site.toml, "
                f"an {ASSET_LINK_PREFIX!r} file nor an http(s)/mailto URL."
            )
        if has_fragment and not fragment:
            raise ValueError(f"Link target {target!r} ends in an empty '#' fragment.")
        suffix = f"#{fragment}" if has_fragment else ""
        if explicit_index:
            if slug == HOME_SLUG:
                return f"{prefix}index.html{suffix}"
            return f"{prefix}{slug}/index.html{suffix}"
        if slug == HOME_SLUG:
            return f"{prefix or './'}{suffix}"
        return f"{prefix}{slug}/{suffix}"

    return resolve


def make_asset_resolver(prefix: str) -> Callable[[str], str]:
    """Build the function templates use to link to a file in ``static/``.

    Content files name images by their path under ``static/`` (for example
    ``"images/people/bulyk.webp"``). Checking each path here means a typo
    stops the build instead of publishing a broken image.

    Parameters
    ----------
    prefix : str
        Relative path from the page being rendered back to the site root.

    Returns
    -------
    Callable[[str], str]
        A function mapping a path under ``static/`` to a relative href under
        the published ``assets/`` folder.

    Raises
    ------
    FileNotFoundError
        From the returned function, if the named file is not in ``static/``.
    """

    def resolve(path: str) -> str:
        if not (STATIC_DIR / path).is_file():
            raise FileNotFoundError(f"Asset {path!r} does not exist in {STATIC_DIR.name}/.")
        return f"{prefix}{ASSET_SUBDIR}/{path}"

    return resolve


def make_public_url_resolver(site_url: str) -> Callable[[str], str]:
    """Build the function that gives a page's full public address.

    Links between pages are relative, but search engines and AI tools need
    full addresses in canonical links, the sitemap and structured data.

    Parameters
    ----------
    site_url : str
        Public address of the site from ``site.toml``, e.g.
        ``"https://titan.science"``.

    Returns
    -------
    Callable[[str], str]
        A function mapping a page slug to its full URL, ending in a slash.

    Raises
    ------
    ValueError
        If ``site_url`` is not an ``https://`` address or ends in a slash.
    """
    if not site_url.startswith("https://") or site_url.endswith("/"):
        raise ValueError(
            f"site_url must start with https:// and not end in a slash, got {site_url!r}."
        )

    def resolve(slug: str) -> str:
        if slug == HOME_SLUG:
            return f"{site_url}/"
        return f"{site_url}/{slug}/"

    return resolve


def describe_organization(site: dict[str, Any], description: str) -> dict[str, Any]:
    """Describe the center as a schema.org organization.

    Parameters
    ----------
    site : dict[str, Any]
        Parsed ``site.toml``.
    description : str
        One-sentence summary of the center.

    Returns
    -------
    dict[str, Any]
        A ``ResearchOrganization`` node for JSON-LD structured data.
    """
    site_url = site["site_url"]
    contact_emails = {
        "general inquiries": site["contact_email"],
        "jobs": site["jobs_email"],
        "website": site["webmaster_email"],
    }
    return {
        "@type": "ResearchOrganization",
        "@id": f"{site_url}/#organization",
        "name": site["name"],
        "alternateName": site["full_name"],
        "url": f"{site_url}/",
        "logo": f"{site_url}/{ASSET_SUBDIR}/brand/titan-logo.svg",
        "description": description,
        "funder": {
            "@type": "Organization",
            "name": site["funder"]["organization_name"],
            "url": site["funder"]["organization_url"],
        },
        "contactPoint": [
            {"@type": "ContactPoint", "contactType": purpose, "email": email}
            for purpose, email in contact_emails.items()
        ],
    }


def describe_person(site: dict[str, Any], person: dict[str, Any]) -> dict[str, Any]:
    """Describe one investigator as a schema.org person.

    Parameters
    ----------
    site : dict[str, Any]
        Parsed ``site.toml``.
    person : dict[str, Any]
        One ``[[groups.people]]`` entry from ``members.toml``.

    Returns
    -------
    dict[str, Any]
        A ``Person`` node for JSON-LD structured data, linked to the center
        through their role in it.
    """
    site_url = site["site_url"]
    return {
        "@type": "Person",
        "@id": f"{site_url}/members/#{person['anchor']}",
        "name": person["name"],
        "url": person["links"][0]["to"],
        "image": f"{site_url}/{ASSET_SUBDIR}/{person['photo']}",
        "knowsAbout": person["focus"],
        "affiliation": [
            {"@type": "Organization", "name": institution} for institution in person["institutions"]
        ],
        "memberOf": {
            "@type": "OrganizationRole",
            "roleName": person["role"],
            "memberOf": {"@id": f"{site_url}/#organization"},
        },
    }


def build_structured_data(
    slug: str, site: dict[str, Any], content: dict[str, dict[str, Any]]
) -> dict[str, Any] | None:
    """Build the machine-readable facts embedded in a page, if it has any.

    The homepage says what the center is and the Members page says who is in
    it. Everything comes from the content files, so it can't drift from the
    visible text.

    Parameters
    ----------
    slug : str
        Page slug from the registry in ``site.toml``.
    site : dict[str, Any]
        Parsed ``site.toml``.
    content : dict[str, dict[str, Any]]
        Every page's parsed content file, by slug.

    Returns
    -------
    dict[str, Any] or None
        A JSON-LD document, or None for pages without structured data.
    """
    organization = describe_organization(site, content[HOME_SLUG]["meta_description"])
    if slug == HOME_SLUG:
        website = {
            "@type": "WebSite",
            "name": site["name"],
            "alternateName": site["full_name"],
            "url": organization["url"],
            "publisher": {"@id": organization["@id"]},
        }
        return {"@context": SCHEMA_CONTEXT, "@graph": [organization, website]}
    if slug == "members":
        people = [
            describe_person(site, person)
            for group in content["members"]["groups"]
            for person in group["people"]
        ]
        return {"@context": SCHEMA_CONTEXT, "@graph": [organization, *people]}
    return None


def validate_page_registry(pages: list[dict[str, Any]]) -> None:
    """Check the page registry in ``site.toml`` before rendering anything.

    Parameters
    ----------
    pages : list[dict[str, Any]]
        The ``[[pages]]`` entries from ``site.toml``.

    Raises
    ------
    ValueError
        If slugs repeat, the homepage is missing or a nav group is unknown.
    FileNotFoundError
        If a page's content file or template does not exist.
    """
    slugs = [page["slug"] for page in pages]
    duplicate_slugs = sorted({slug for slug in slugs if slugs.count(slug) > 1})
    if duplicate_slugs:
        raise ValueError(f"Duplicate page slugs in site.toml: {duplicate_slugs}")
    if HOME_SLUG not in slugs:
        raise ValueError(f"site.toml must define a page with slug {HOME_SLUG!r}.")

    for page in pages:
        if page["nav"] not in NAV_GROUPS:
            raise ValueError(
                f"Page {page['slug']!r} has nav {page['nav']!r}; expected one of {NAV_GROUPS}."
            )
        content_path = CONTENT_DIR / f"{page['slug']}.toml"
        if not content_path.is_file():
            raise FileNotFoundError(
                f"Missing content file for page {page['slug']!r}: {content_path}"
            )
        template_path = TEMPLATE_DIR / page["template"]
        if not template_path.is_file():
            raise FileNotFoundError(f"Missing template for page {page['slug']!r}: {template_path}")


def group_navigation(pages: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Pick out the pages that get a tab in the header.

    Parameters
    ----------
    pages : list[dict[str, Any]]
        The ``[[pages]]`` entries from ``site.toml``, in navigation order.

    Returns
    -------
    dict[str, list[dict[str, Any]]]
        The header tabs under ``"primary"``, keeping registry order.
    """
    return {"primary": [page for page in pages if page["nav"] == "primary"]}


def collect_launch_warnings(site: dict[str, Any]) -> list[str]:
    """List launch settings that still need the center's input.

    Parameters
    ----------
    site : dict[str, Any]
        Parsed ``site.toml``.

    Returns
    -------
    list[str]
        One human-readable line per unresolved setting; empty when the site
        is ready for public launch.
    """
    warnings = []
    if not site["contact_form_url"]:
        warnings.append("contact_form_url is empty, so the Contact page shows no form button.")
    if not site["funder"]["logo"]:
        warnings.append(
            "funder.logo is empty, so a text badge stands in for the NHGRI/NIH logo in the header."
        )
    if not site["allow_search_indexing"]:
        warnings.append(
            "allow_search_indexing is false, so every page asks search engines not to index it."
        )
    return warnings


def create_environment() -> Environment:
    """Create the Jinja2 environment used for every page.

    ``StrictUndefined`` makes a missing content field stop the build with an
    error instead of silently rendering an empty string.

    Returns
    -------
    Environment
        Environment loading templates from ``templates/`` with HTML escaping.
    """
    return Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render_page(
    page: dict[str, Any],
    shared_context: dict[str, Any],
    environment: Environment,
    output_dir: Path,
) -> Path:
    """Render one page and write it to the output directory.

    Parameters
    ----------
    page : dict[str, Any]
        This page's entry from the registry in ``site.toml``.
    shared_context : dict[str, Any]
        Template variables common to every page (site settings, navigation,
        the page registry, every page's content and the preview flag).
    environment : Environment
        Jinja2 environment from :func:`create_environment`.
    output_dir : Path
        Root of the rendered site.

    Returns
    -------
    Path
        Path of the written HTML file.
    """
    slug = page["slug"]
    prefix = root_prefix(slug)
    content = shared_context["content"]

    # Preview builds get handed to reviewers who may open them straight from
    # disk, so their links name each index.html rather than relying on a server.
    asset = make_asset_resolver(prefix)
    link = make_link_resolver(
        prefix, set(shared_context["pages"]), explicit_index=shared_context["preview"], asset=asset
    )

    template = environment.get_template(page["template"])
    html = template.render(
        **shared_context,
        page=content[slug],
        slug=slug,
        structured_data=build_structured_data(slug, shared_context["site"], content),
        root=prefix,
        link=link,
        asset=asset,
    )

    output_path = page_output_path(slug, output_dir)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


def write_discovery_files(
    shared_context: dict[str, Any], environment: Environment, output_dir: Path
) -> None:
    """Write the root files that guide search engines and AI tools.

    Parameters
    ----------
    shared_context : dict[str, Any]
        Template variables from :func:`render_site`.
    environment : Environment
        Jinja2 environment from :func:`create_environment`.
    output_dir : Path
        Root of the rendered site.
    """
    for filename in DISCOVERY_FILENAMES:
        text = environment.get_template(filename).render(**shared_context)
        (output_dir / filename).write_text(text.rstrip() + "\n", encoding="utf-8")


def copy_static_assets(output_dir: Path) -> None:
    """Copy the stylesheet and script into the rendered site.

    Files are overwritten in place. Nothing is deleted, so an asset removed
    from ``static/`` must also be removed from the output by hand.

    Parameters
    ----------
    output_dir : Path
        Root of the rendered site.
    """
    shutil.copytree(STATIC_DIR, output_dir / ASSET_SUBDIR, dirs_exist_ok=True)


def render_site(output_dir: Path, preview: bool) -> list[Path]:
    """Render every page plus static assets into ``output_dir``.

    Parameters
    ----------
    output_dir : Path
        Root of the rendered site. Created if missing.
    preview : bool
        If True, pages carry a preview banner and flag unconfigured launch
        details. Preview output must never be published.

    Returns
    -------
    list[Path]
        Paths of the written HTML pages, in registry order.
    """
    site = load_toml(CONTENT_DIR / "site.toml")
    pages = site["pages"]
    validate_page_registry(pages)

    shared_context = {
        "site": site,
        "nav": group_navigation(pages),
        "pages": {page["slug"]: page for page in pages},
        "content": {
            page["slug"]: load_toml(CONTENT_DIR / f"{page['slug']}.toml") for page in pages
        },
        "preview": preview,
        # Preview copies must stay out of search results whatever the setting.
        "discoverable": site["allow_search_indexing"] and not preview,
        "page_url": make_public_url_resolver(site["site_url"]),
        # Full addresses for any content link, for files read away from the
        # site (llms.txt), where relative links mean nothing.
        "absolute_link": make_link_resolver(
            f"{site['site_url']}/",
            {page["slug"] for page in pages},
            asset=make_asset_resolver(f"{site['site_url']}/"),
        ),
        "is_external": is_external,
    }
    environment = create_environment()

    output_dir.mkdir(parents=True, exist_ok=True)
    written_pages = [render_page(page, shared_context, environment, output_dir) for page in pages]
    copy_static_assets(output_dir)
    if shared_context["discoverable"]:
        write_discovery_files(shared_context, environment, output_dir)

    # GitHub Pages would otherwise run Jekyll over the already-built output.
    (output_dir / ".nojekyll").touch()
    return written_pages


def list_shareable_files(site_dir: Path) -> list[Path]:
    """List the files of a rendered site that belong in a shared preview.

    Hidden files (``.nojekyll``) only matter to GitHub Pages, and would show
    up as clutter for reviewers on Windows.

    Parameters
    ----------
    site_dir : Path
        Root of a rendered site.

    Returns
    -------
    list[Path]
        Every non-hidden file under ``site_dir``, sorted by path.
    """
    return sorted(
        path for path in site_dir.rglob("*") if path.is_file() and not path.name.startswith(".")
    )


def write_preview_zip(zip_path: Path) -> int:
    """Build the preview and pack it into a zip reviewers can open from disk.

    The preview is rendered into a fresh temporary directory rather than
    ``_preview/``, so files left over from earlier builds never end up in the
    zip. Inside the zip everything sits in one folder: the launcher page at
    the top and the site itself in ``site/``.

    Parameters
    ----------
    zip_path : Path
        Where to write the zip. An existing file at this path is replaced.

    Returns
    -------
    int
        Number of files in the zip, including the launcher page.
    """
    package_root = Path(PACKAGE_FOLDER_NAME)
    with tempfile.TemporaryDirectory() as scratch_dir:
        site_dir = Path(scratch_dir)
        render_site(site_dir, preview=True)
        site_files = list_shareable_files(site_dir)

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            launcher_name = package_root / PACKAGE_LAUNCHER_NAME
            archive.writestr(launcher_name.as_posix(), PACKAGE_LAUNCHER_HTML)
            for path in site_files:
                archive_name = package_root / PACKAGE_SITE_SUBDIR / path.relative_to(site_dir)
                archive.write(path, archive_name.as_posix())

    return len(site_files) + 1


def encode_site_files(site_dir: Path) -> str:
    """Pack a rendered site into the payload read by the single-file loader.

    Parameters
    ----------
    site_dir : Path
        Root of a rendered site.

    Returns
    -------
    str
        Base64 text of a gzipped JSON object that maps each file's path
        (relative to ``site_dir``, with forward slashes) to its text, or to
        base64 text for images.

    Raises
    ------
    ValueError
        If the site holds a file type the loader does not know how to serve,
        since the loader would otherwise fail on it in the reviewer's browser.
    """
    files: dict[str, str] = {}
    for path in list_shareable_files(site_dir):
        relative = path.relative_to(site_dir).as_posix()
        if path.suffix in OFFLINE_TEXT_SUFFIXES:
            files[relative] = path.read_text(encoding="utf-8")
        elif path.suffix in OFFLINE_BINARY_SUFFIXES:
            files[relative] = base64.b64encode(path.read_bytes()).decode("ascii")
        else:
            raise ValueError(
                f"{relative}: the single-file preview can't serve {path.suffix!r} files. "
                "Add the type to OFFLINE_*_SUFFIXES and to the loader's mimeTypes."
            )
    packed = gzip.compress(json.dumps(files, ensure_ascii=False).encode("utf-8"))
    return base64.b64encode(packed).decode("ascii")


def write_offline_preview(html_path: Path) -> int:
    """Build the preview and pack it into one HTML file reviewers can open from disk.

    As with the zip, the preview is rendered into a fresh temporary directory
    so files left over from earlier builds are never included.

    Parameters
    ----------
    html_path : Path
        Where to write the file. An existing file at this path is replaced.

    Returns
    -------
    int
        Number of site files packed into the page.
    """
    with tempfile.TemporaryDirectory() as scratch_dir:
        site_dir = Path(scratch_dir)
        render_site(site_dir, preview=True)
        file_count = len(list_shareable_files(site_dir))
        payload = encode_site_files(site_dir)

    html_path.write_text(
        OFFLINE_LOADER_HTML.replace(OFFLINE_PAYLOAD_PLACEHOLDER, payload), encoding="utf-8"
    )
    return file_count


def main() -> None:
    """Parse command-line options, build the site and report what was written."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--preview",
        action="store_true",
        help=f"Build a private review copy into {PREVIEW_OUTPUT_DIR.name}/ instead of {PUBLIC_OUTPUT_DIR.name}/.",
    )
    parser.add_argument(
        "--zip",
        action="store_true",
        help=f"Pack the private review copy into {PACKAGE_ZIP_PATH.name} for reviewers to open from disk.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help=f"Pack the private review copy into the single file {OFFLINE_HTML_PATH.name}, which plays the homepage animation when opened from disk.",
    )
    arguments = parser.parse_args()

    if arguments.zip:
        file_count = write_preview_zip(PACKAGE_ZIP_PATH)
        print(f"Wrote {PACKAGE_ZIP_PATH.relative_to(PROJECT_DIR)} ({file_count} files)")
    elif arguments.offline:
        file_count = write_offline_preview(OFFLINE_HTML_PATH)
        size_mb = OFFLINE_HTML_PATH.stat().st_size / BYTES_PER_MB
        print(
            f"Wrote {OFFLINE_HTML_PATH.relative_to(PROJECT_DIR)} "
            f"({file_count} files packed, {size_mb:.1f} MB)"
        )
    else:
        output_dir = PREVIEW_OUTPUT_DIR if arguments.preview else PUBLIC_OUTPUT_DIR
        written_pages = render_site(output_dir, preview=arguments.preview)
        print(f"Wrote {len(written_pages)} pages to {output_dir.relative_to(PROJECT_DIR)}/")
        for path in written_pages:
            print(f"  {path.relative_to(PROJECT_DIR)}")

    warnings = collect_launch_warnings(load_toml(CONTENT_DIR / "site.toml"))
    if warnings:
        print("\nBefore public launch:")
        for warning in warnings:
            print(f"  - {warning}")


if __name__ == "__main__":
    main()
