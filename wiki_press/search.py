"""Fold tag names into the wiki's own search index."""

import frappe
from wiki.frappe_wiki.doctype.wiki_document.wiki_sqlite_search import WikiSQLiteSearch

from wiki_press.tags import get_document_tags


def assert_upstream_search_contract() -> None:
	if not hasattr(WikiSQLiteSearch, "prepare_document"):
		frappe.throw("wiki_press: upstream WikiSQLiteSearch.prepare_document is gone (rebase break)")
	if not hasattr(WikiSQLiteSearch, "index_doc"):
		frappe.throw("wiki_press: upstream SQLiteSearch.index_doc is gone (rebase break)")


def _install_tag_enrichment() -> None:
	if getattr(WikiSQLiteSearch, "_wiki_press_tag_patch", False):
		return
	assert_upstream_search_contract()
	_orig = WikiSQLiteSearch.prepare_document

	def prepare_document(self, doc):
		prepared = _orig(self, doc)
		if prepared:
			tags = get_document_tags(doc.name)
			if tags:
				prepared["content"] = (prepared.get("content") or "") + "\n" + " ".join(tags)
		return prepared

	WikiSQLiteSearch.prepare_document = prepare_document
	WikiSQLiteSearch._wiki_press_tag_patch = True


_install_tag_enrichment()


class WikiPressSearch(WikiSQLiteSearch):
	"""Registered in the sqlite_search hook only so this module is imported (installing the patch above)."""

	pass
