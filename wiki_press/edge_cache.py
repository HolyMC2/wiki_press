"""A guest's public manual page leaves with a shared-cache life and no cookies."""

import frappe

from wiki_press import edge_policy

_RENDERED = "wiki_press_rendered_page"


def note_rendered(doc) -> None:
	"""Called once the page's own access checks passed for this request's user."""
	frappe.flags[_RENDERED] = doc.name


def _page(name: str) -> edge_policy.Page:
	from wiki.permissions import can_read_space

	doc = frappe.get_cached_doc("Wiki Document", name)
	space = doc.get_wiki_space()
	# The page's read check goes by its own space field when it has one and its publish check
	# by the space of its tree: a guest must be able to read both.
	spaces = {space.name, doc.wiki_space or space.name} if space else set()
	return edge_policy.Page(
		route=doc.route or "",
		published=bool(doc.is_published),
		leaf=not doc.is_group and not doc.is_external_link,
		space_published=bool(spaces)
		and all(frappe.get_cached_value("Wiki Space", each, "is_published") for each in spaces),
		guest_reads=bool(spaces) and all(can_read_space(each, "Guest") for each in spaces),
	)


def after_request(response=None, request=None) -> None:
	"""`after_request` hook. Leaves every answer alone but the one `edge_policy.refusal` passes."""
	name = frappe.flags.get(_RENDERED)
	if not name or response is None or request is None:
		return
	token = (frappe.session.get("data") or {}).get("csrf_token") or ""
	answer = edge_policy.Answer(
		method=request.method,
		path=request.path,
		target=request.environ.get("RAW_URI") or "",
		query=bool(request.query_string),
		credentials=bool(request.headers.get("Authorization"))
		or request.cookies.get("sid") not in (None, "", "Guest"),
		accept_language=request.headers.get("Accept-Language") or "",
		user=frappe.session.user,
		status=response.status_code,
		html=response.mimetype == "text/html",
		language=frappe.local.lang or "",
		token=token,
		body=response.get_data(),
		page=_page(name),
	)
	if edge_policy.refusal(answer):
		return
	response.set_data(edge_policy.without_token(answer.body, token))
	response.headers["Cache-Control"] = edge_policy.PUBLIC
	response.headers[edge_policy.EDGE_HEADER] = edge_policy.EDGE
	response.headers["Content-Language"] = answer.language
	response.vary.update(edge_policy.VARY)
	# A shared cache refuses, or worse repeats, an answer that sets cookies.
	cookies = frappe.local.cookie_manager
	cookies.cookies.clear()
	cookies.to_delete.clear()
