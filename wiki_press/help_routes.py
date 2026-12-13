"""Which manual page a screen opens: the Wiki Help Mapping lookup."""

import frappe

from wiki_press import help_paths

MAPPING = "Wiki Help Mapping"
# a row of these types answers every screen whose address starts with its key
PREFIX_TYPES = ("SPA Route",)
ANY = "*"
MAX_KEY = 140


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
	rows = frappe.get_all(
		MAPPING,
		filters={"context_type": context_type, "context_key": ["in", [*wanted, ANY]], "enabled": 1},
		fields=["context_key", "wiki_route"],
		limit_page_length=len(wanted) + 1,
	)
	found = {row.context_key: row.wiki_route for row in rows}
	return next((found[key] for key in [*wanted, ANY] if found.get(key)), None)
