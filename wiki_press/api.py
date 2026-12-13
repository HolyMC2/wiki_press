"""Public API surface of wiki_press."""

from uuid import uuid4

import frappe
from frappe.rate_limiter import rate_limit
from wiki.permissions import can_read_space, can_write_space

from wiki_press import help_paths, help_routes
from wiki_press.builder import build, enqueue_build

# every site of a server asks from one address, and each keeps its answers for an hour
HELP_ROUTE_LIMIT = 300


def _assert_can_build(doc):
	if not (can_write_space(doc.space) or frappe.has_permission("Wiki Book", "write", doc)):
		frappe.throw("Not permitted to build this book", frappe.PermissionError)


@frappe.whitelist()
def build_book(book: str) -> dict:
	"""Enqueue a book build."""
	doc = frappe.get_doc("Wiki Book", book)
	_assert_can_build(doc)
	task_id = str(uuid4())
	enqueue_build(doc.name, task_id=task_id)
	return {"task_id": task_id}


@frappe.whitelist()
def build_book_now(book: str) -> dict:
	"""Synchronous build (small books / scripting). Same permissions."""
	doc = frappe.get_doc("Wiki Book", book)
	_assert_can_build(doc)
	return build(doc.name)


@frappe.whitelist()
def get_help_url(context_type: str, context_key: str) -> str | None:
	"""Resolve a manual URL for an ERP context."""
	route = help_routes.route(context_type, context_key)
	base = (frappe.conf.get("wiki_help_base_url") or "").rstrip("/")
	if route:
		return f"{base}/{route}" if base else f"/{route}"
	return base or None


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=lambda: HELP_ROUTE_LIMIT, seconds=60)
def help_route(context_type: str = "", context_key: str = "") -> dict:
	"""A site with no manual of its own asks which page a screen opens: {"route": …}, or {} when no row fits."""
	route = help_routes.route(str(context_type or "")[:40], str(context_key or "")[: help_paths.MAX_LENGTH])
	return {"route": route} if route else {}


@frappe.whitelist(allow_guest=True)
def download_book(book: str):
	"""Serve the LAST BUILT PDF. Never builds on demand (guest DoS guard)."""
	doc = frappe.get_doc("Wiki Book", book)
	is_guest = frappe.session.user in (None, "", "Guest")
	# Every not-permitted / not-ready path returns 404 so a guest cannot
	# distinguish a real private book from a nonexistent name (no existence
	# leak across sequential WB-##### ids).
	if is_guest and not doc.public_download:
		frappe.throw("Not found", frappe.DoesNotExistError)
	if not can_read_space(doc.space):
		frappe.throw("Not found", frappe.DoesNotExistError)
	if not doc.last_built_file:
		frappe.throw("Not found", frappe.DoesNotExistError)

	file_doc = frappe.get_doc("File", {"file_url": doc.last_built_file})
	frappe.local.response.filename = file_doc.file_name
	frappe.local.response.filecontent = file_doc.get_content()
	frappe.local.response.type = "download"
