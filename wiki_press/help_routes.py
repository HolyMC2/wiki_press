"""Which manual page a screen opens: the Wiki Help Mapping lookup."""

import frappe

from wiki_press import help_paths

MAPPING = "Wiki Help Mapping"
# a row of these types answers every screen whose address starts with its key
PREFIX_TYPES = ("SPA Route",)
ANY = "*"
MAX_KEY = 140
CACHE_KEY = "wiki_press:help_routes"
CACHE_TTL = 3600


def _drop_cache() -> None:
	frappe.cache.delete_value(CACHE_KEY)


def clear_cache() -> None:
	"""Invalidate the cached help mapping map now and after the transaction settles."""
	_drop_cache()
	after_commit = getattr(getattr(frappe.db, "after_commit", None), "add", None)
	if callable(after_commit):
		after_commit(_drop_cache)
	after_rollback = getattr(getattr(frappe.db, "after_rollback", None), "add", None)
	if callable(after_rollback):
		after_rollback(_drop_cache)


def _mapping_index() -> dict[str, dict[str, str]]:
	cached = frappe.cache.get_value(CACHE_KEY)
	if isinstance(cached, dict):
		return cached
	rows = frappe.get_all(
		MAPPING,
		filters={"enabled": 1},
		fields=["context_type", "context_key", "wiki_route"],
		limit_page_length=0,
	)
	index: dict[str, dict[str, str]] = {}
	for row in rows or []:
		if row.context_type and row.context_key and row.wiki_route:
			normalized = str(row.context_key).strip().lower()
			if normalized:
				index.setdefault(row.context_type, {})[normalized] = row.wiki_route
	frappe.cache.set_value(CACHE_KEY, index, expires_in_sec=CACHE_TTL)
	return index


def types() -> list[str]:
	"""The context types a mapping may have, as the DocType lists them."""
	options = frappe.get_meta(MAPPING).get_field("context_type").options or ""
	return [option for option in options.split("\n") if option]


def keys(context_type: str, context_key: str) -> list[str]:
	"""The keys to look for, best first; none when the key is not one a row could have."""
	if context_type in PREFIX_TYPES:
		return help_paths.prefixes(context_key)
	key = str(context_key or "").strip()
	return [key] if key and key != ANY and len(key) <= MAX_KEY else []


def route(context_type: str, context_key: str) -> str | None:
	"""The manual route of the enabled row that fits best: the longest matching key, then the type's «*»."""
	if context_type not in types():
		return None
	wanted = keys(context_type, context_key)
	found = _mapping_index().get(context_type) or {}
	return next(
		(found[norm] for key in [*wanted, ANY] if (norm := str(key).strip().lower()) and found.get(norm)),
		None,
	)
