# TITAN website

Static website for TITAN, the Transcription Factor Isoform Tracking and Analysis Network. The public copy lives in plain-text content files, a small Python script renders them into HTML, and GitHub Pages serves the result from `docs/`.

## Layout

| Path | What it holds |
| --- | --- |
| `content/site.toml` | Site name, header tabs, funder mark, footer, the center's email addresses, launch settings (contact form, search indexing) and resource status labels. |
| `content/<page>.toml` | All public copy for one page: `home`, `news`, `members`, `projects` (the four overarching projects), `approaches`, `resources`, `publications`, `join` (positions, collaboration and training) and `contact`. Images are named by their path under `static/`. |
| `templates/` | Jinja2 page layouts. `standard.html` is shared by Join us and Contact. |
| `static/` | Everything copied to `docs/assets/` on build: `site.css`, `site.js`, the logo (`brand/`), photos and figures (`images/`) and the homepage animation (`molecular/`). |
| `build.py` | Renders everything into `docs/` (public) or `_preview/` (private review copy), or packs the review copy for sharing. |
| `tools/` | One-off scripts: `make_logo.py` redraws the logo in the site colors, `prune_regulatory_pack.py` cuts the animation's data file down to what it draws. |
| `tests/` | Checks that every route exists, every link resolves and nothing private reaches the public build. |
| `docs/` | The generated site. Do not edit by hand; it is overwritten on every build. |

## Editing and building

Edit the relevant file in `content/`, then rebuild:

```bash
python build.py            # public build into docs/
python build.py --preview  # private review build into _preview/
pytest                     # check the public build
```

To look at the result locally:

```bash
python -m http.server 8000 --directory docs
```

and open http://localhost:8000.

Buttons and links in content files point at pages by slug (`to = "projects"`), at a section of a page (`to = "join#collaborate"`) or at full URLs (`to = "https://..."`). An unknown slug stops the build with an error, as does any missing content field, and the tests check that every `#section` exists, so typos fail loudly rather than producing a broken page.

The header tabs are the pages with `nav = "primary"` in `content/site.toml`, in the order listed there.

The preview build adds a banner to every page and flags missing launch details in place (for example, where the contact link will go). Its links point straight at each page's `index.html`, so it also works opened from disk without a web server. It's gitignored and should never be published.

## Sharing a preview with reviewers

The easiest option is a single file:

```bash
python build.py --offline   # writes TITAN-website-preview.html (about 18 MB)
```

Reviewers just double-click it and the whole site opens in their browser, homepage animation included. Share it as a Dropbox or Box link, since it's too big for most email. It needs a current browser (Chrome, Edge, Firefox or Safari from the last couple of years).

There's also a zip, if someone would rather have the site as a folder of pages:

```bash
python build.py --zip   # writes TITAN-website-preview.zip
```

Browsers won't run the homepage animation from files opened off disk, so in the zipped copy the animation area stays empty, with a note saying where to see it. Share the zip as a Dropbox or Box link rather than an email attachment, since Gmail and a lot of institutional mail servers block zips that contain JavaScript. Reviewers don't need anything installed. They just:

1. Unzip it. On a Mac, double-click it. On Windows, right-click → Extract All first, because opening files from inside an unextracted zip breaks the links between pages.
2. Open the `TITAN website preview` folder and double-click `Open the TITAN website.html`.

The site opens in their browser. Without an internet connection the pages still work, just in the computer's default font. After changing anything, re-run `python build.py --offline` (or `--zip`) and re-share.

## Deploying to GitHub Pages

1. Commit the project, including the built `docs/` folder.
2. On GitHub, open Settings → Pages and choose "Deploy from a branch", branch `main`, folder `/docs`.

All links are relative, so the site works both at `https://<user>.github.io/<repo>/` and on a custom domain. `docs/.nojekyll` stops GitHub from running Jekyll over the built files.

`TITAN_website_copy_and_agent_handoff.md` is gitignored because its Part B is private build guidance. Keep it out of any public repository.

## Before public launch

The build prints a reminder for the first three items while they are unresolved.

- **Contact.** The general (`contact_email`), jobs (`jobs_email`) and website (`webmaster_email`) addresses in `content/site.toml` are listed in every page's footer, and the general address is also a button on the Contact page. The Join us page links to the jobs address from `content/join.toml`, so change it there too. Check that each address is set up and forwards to the right people before launch. A Google Form is optional: set `contact_form_url` to add a form button beside the email one.
- **Funder logo.** Put the official NHGRI/NIH logo file in `static/brand/` and set `logo` under `[funder]` in `content/site.toml` (for example `logo = "brand/nhgri-logo.svg"`). Until then a text badge reading "NHGRI · NIH" stands in. Check with the NHGRI program officer that the center may use the logo. The header mark and the homepage badge link to NHGRI's CEGS awards list (`url` under `[funder]`).
- **Search indexing.** Set `allow_search_indexing = true` in `content/site.toml`. Until then every page carries `noindex, nofollow`.
- **People.** Confirm names, roles and affiliations in `content/members.toml`. Add verified lab or profile links with a `links` array on each person.
- **Resources.** When something is released, change its `status` in `content/resources.toml` and add a `links` array with the real access and documentation URLs.
- **News, publications, events and openings.** Add confirmed items only (see the comments in `content/news.toml` and `content/publications.toml`). When the postdoc ad goes up, swap the `status` line in the Postdoctoral researchers section of `content/join.toml` for a `links` array pointing at it.
- **Health and disease examples.** The four examples on the homepage (`[biology]` in `content/home.toml`) and the biology added to the research directions in `content/projects.toml` summarize published work, each linked to its PubMed record. Have a PI read them before launch.
- **Award acknowledgment.** Confirm the support statement wording in `content/site.toml` and add an award number if NHGRI requires one.
- **Identity.** Confirm the TITAN name and expansion. The logo and favicon in `static/brand/` are a redraw of the supplied TITAN logo in the site colors (`python tools/make_logo.py` regenerates them). Confirm the center is happy with it.
- **Figures and photos.** The approach figures, portraits and animation came from the prototype site the center circulated. Confirm the center wants each one public, and that portrait sources are happy for them to be reused (credits are shown under each photo).
