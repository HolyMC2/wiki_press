app_name = "wiki_press"
app_title = "Wiki Press"
app_publisher = "docomexico"
app_description = (
    "Companion app for Frappe Wiki: whole-book PDF export, git publish, "
    "canonical SEO, contextual help"
)
app_email = "marcoantonioponcevaldez@gmail.com"
app_license = "MIT"

required_apps = ["wiki"]

app_include_js = ["/assets/wiki_press/js/wiki_press_help.js"]

fixtures = [
    {"dt": "Wiki Help Mapping"},
    {"dt": "Custom Field", "filters": [["name", "in", ["Wiki Document-wiki_tags"]]]},
]

# Saving one of these again with the same values does nothing, so a migrate leaves out the rows the
# site already holds (muelle's scripts/lib/known_fixtures.py).
fixtures_compare_first = ["Wiki Help Mapping"]

doc_events = {
    # On CR merge: rebuild watching books + publish to configured git repos.
    # Both enqueues are deduplicated by job_id, so a burst of merges costs
    # one build / one push.
    "Wiki Change Request": {"on_update": "wiki_press.events.on_change_request_update"},
    # Tags are edited via Desk (custom field) — keep the search index fresh.
    # before_save: reroute local image refs in manual/manual-tecnico pages to
    # the central R2 store (no-op until R2 is configured in site_config).
    "Wiki Document": {
        "before_save": "wiki_press.assets.reroute_hook",
        "on_update": "wiki_press.tags.reindex_on_tag_change",
    },
    # Space role change may flip guest-readability -> re-privatize book files.
    "Wiki Space": {"on_update": "wiki_press.builder.reprivatize_books_for_space"},
}

# Additional search class sharing upstream's index file: builds after
# upstream (install order) so the final index includes tag names; the wiki
# SPA's query path is untouched.
sqlite_search = ["wiki_press.search.WikiPressSearch"]

scheduler_events = {
    "cron": {
        # Tenant freshness: pull every enabled Wiki Pull Source. Upstream's
        # GitHub sync only has webhook/manual triggers; this adds the cron.
        "*/30 * * * *": ["wiki_press.git_pull.pull_all_enabled"],
    },
}

# Rewrites canonical_url on wiki pages when site_config wiki_canonical_base
# is set (tenant sites only — the master leaves it unset). Doctype-class
# override because WikiDocumentRenderer bypasses the website context
# pipeline (update_website_context never fires for wiki pages).
override_doctype_class = {"Wiki Document": "wiki_press.overrides.WikiDocumentCanonical"}
