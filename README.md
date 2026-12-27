# Wiki Press

Companion app for [Frappe Wiki](https://github.com/frappe/wiki) v3. Adds what a
product manual needs on top of the upstream wiki, with **zero core edits**:

| Module | Status | What it does |
|---|---|---|
| Book PDF exporter | ✅ | Compile a Wiki Space (or subtree) into a book-style PDF — cover, TOC with real page numbers, running headers, PDF outline — one WeasyPrint pass |
| Git publish | ✅ | Push merged wiki content to a git repo in exactly the layout upstream's one-way sync imports back |
| Git pull (local transport) | ✅ | Drive upstream's sync engine from a plain git clone — any remote, no GitHub App, content read-only on the target |
| Canonical SEO | ✅ | Point synced tenant copies' `rel=canonical` at the master docs domain |
| Contextual help | ✅ | Map DocTypes / POS screens / storefront pages to manual routes; «Manual» entry in the Desk Help menu |
| Courses | ✅ | Ship a course as files and put it into a Wiki Space as drafts, then publish it |

## How it fits together

```
master site (editable, CR review)
   └─ Wiki Publish Target ──merge──▶ hub git repo (bare, bench-local or remote)
                                        │
tenant sites (read-only copies) ◀──cron─┘   Wiki Pull Source per space
```

## Usage

**Book PDF** — create a *Wiki Book* (space, language, paper size, cover), press
**Generar PDF** on the form (or `wiki_press.api.build_book`). Download mirrors
the space's read access: public space → public file + guest endpoint; restricted
space → private file served only through `api.download_book`. Books rebuild
automatically on Change Request merge (`auto_rebuild_on_merge`), deduplicated,
hash-gated. Failures land in *Last Build Error* on the form.

**Distribution** — on the master, create a *Wiki Publish Target* (space, remote
URL, branch, subdir). On each tenant, create the space (roles included) and a
*Wiki Pull Source* pointing at the same repo/subdir; the `*/30` cron pulls, or
call `wiki_press.git_pull.pull_source`. A space cannot be both target and source.
A `file://` remote is a path on the tenant's own bench, so a site that moves to
another cell needs a hub it can reach there.

A pull that fails (remote gone or unreachable, wipe guard, a space sync that
ends in *Error*) is recorded on the source (*Last Status*, *Last Error*,
*Consecutive Failures*) and the cron skips it until *Next Attempt After*: 30 min
after the first failure, doubling up to a day. *Sincronizar ahora* always tries.
A full pull (the space ends in *Success*), re-enabling the source, or a change
to its remote, branch or subdir clears the wait. The Error Log gets one row when
a failure streak starts or its error changes (numbers such as git's timings do
not count), then at most one a day.

**Courses** — a course ships as Markdown under `wiki_press/cursos/<course>/`,
in the layout *Git publish* writes (front matter `title`, `slug`, `order`,
`published`; the folder's `README.md` names its group). On the site where the
space is edited, `bench --site <site> execute wiki_press.courses.install
--kwargs '{"course": "<course>", "space": "<space route>"}'` creates or updates
the group and its pages as drafts; add `"publish": 1` to publish them. Running
it again changes only what the files changed. A space that is a pulled copy is
refused. `certificacion-partners` is the partner certification course: an
overview, four lessons and the practical exam's checklist.

**Shared cache** — a guest's GET of a published page of a published space that names the
Guest role leaves with `Cache-Control: public, max-age=60`, `CDN-Cache-Control: public,
max-age=600, stale-while-revalidate=86400`, no `Set-Cookie` and an empty request token, so a CDN in front of
the site may keep it (`wiki_press/edge_policy.py` lists every case that is refused: a signed-in
reader, credentials, a query, any other method or status, a page with a posting form or a token,
a page not written in the language the browser asks for first). Nothing purges a saved page:
for a day after an edit or an unpublish, the first reader at each of the CDN's locations may get
the old page once; purge its address at the CDN to take a page down at once. The CDN needs its own rule to
keep HTML, and that rule must pass requests with a session cookie to the site.

**Credentials** — never in doctypes. https remotes read
`wiki_press_git_token` from site_config; `file://` and ssh remotes need none.

**site_config keys**

| Key | Where | Effect |
|---|---|---|
| `wiki_press_git_token` | master/tenants using https remotes | injected per-command into git URLs |
| `wiki_canonical_base` | tenant sites only | canonical URL base for synced wiki pages (needs backend restart) |
| `wiki_help_base_url` | sites without a local manual | absolute base for contextual-help links |

**Contextual help** — *Wiki Help Mapping* rows map a context (`DocType` /
`Desk Page` / `POS Screen` / `Storefront Page` / `SPA Route` + key, `*` =
fallback per type) to a manual route. An `SPA Route` key is the start of a
screen's address (`/crm/equipo`): it answers every screen under it, whole
segments only, and the longest matching row wins (`/crm/equipo/persona/x` opens
the `/crm/equipo` row; `wiki_press/help_paths.py`, `help_routes.py`).
`wiki_press.api.get_help_url(context_type, context_key)` resolves for a signed-in
screen of this site; the bundled Desk script adds a «Manual» Help-menu entry.
`wiki_press.api.help_route` answers the same question for a site that has no
manual of its own and reads this one (`wiki_help_base_url`): a GET open to
guests, limited per address, that returns `{"route": …}` or `{}` and nothing
else. Default es-MX mappings ship as fixtures.

## Design rules

- Vertical-neutral: no shop-specific logic; everything is doctype data.
- Layered: thin `api.py`; work in `builder/`, `pdf/`, `git_publish`, `git_pull`, `queries.py`.
- Library code never commits — job wrappers and the request lifecycle do.
- Upstream-friendly: generally useful pieces are frappe/wiki PR candidates
  (git push-back, book PDF).

## Guide tool

`tools/guia/` builds «¿Cómo hago…?» guides (marked shots, critique, wiki page,
help rows, playbook stub, phone video) from one source per guide, shot on a lab
site. See [tools/guia/README.md](tools/guia/README.md).

## Requirements

- Frappe ≥ 16, frappe/wiki v3 ≥ develop@3dd6507 (needs the git-sync engine; rc.5 is too old)
- WeasyPrint ≥ 68 (pip; pango/cairo system libs), pygments
- `git` CLI in the backend/worker image

## License

MIT
