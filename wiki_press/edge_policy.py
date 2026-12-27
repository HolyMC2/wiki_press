"""Whether one answer of the manual may be kept by a shared cache. No site needed."""

import re
from dataclasses import dataclass
from urllib.parse import quote

# A browser keeps the page one minute.
PUBLIC = "public, max-age=60"

# A CDN keeps it ten minutes, and for a day more hands out its copy at once while it fetches a
# new one behind the reader. No purge follows a save: after an edit the first reader at each of
# the CDN's locations may get the old page once. The CDN's life has its own header because
# `s-maxage` forbids a shared cache to serve stale, and so do `must-revalidate`,
# `proxy-revalidate` and `no-cache`.
EDGE_HEADER = "CDN-Cache-Control"
EDGE = "public, max-age=600, stale-while-revalidate=86400"

# What the page depends on besides its address. A cache that keys on none of them must be told
# to pass such requests through; the answer names them so that one that does can.
VARY = ("Cookie", "Accept", "Accept-Language")

_TOKEN_SLOT = b"window.CSRF_TOKEN = '%s'"
_TOKEN_LEFT = re.compile(rb"csrf_token['\"]?\s*[:=]\s*['\"][^'\"]+['\"]|name=['\"]csrf_token", re.IGNORECASE)
_POSTING_FORM = re.compile(rb"<form\b[^>]*\s(?:action|method)\s*=", re.IGNORECASE)


@dataclass(frozen=True)
class Page:
	"""The document that was written out, as the site holds it now."""

	route: str
	published: bool
	leaf: bool  # neither a group nor a link to another site
	space_published: bool  # False too for a page that belongs to no space
	guest_reads: bool  # the space names the Guest role


@dataclass(frozen=True)
class Answer:
	method: str
	path: str
	target: str  # the address as it was sent, before any decoding; «» when the server does not say
	query: bool
	credentials: bool  # an Authorization header, or a session cookie that is not the guest's
	accept_language: str
	user: str
	status: int
	html: bool
	language: str  # the language the page was written out in
	token: str  # this request's session token
	body: bytes
	page: Page | None


def primary(language: str) -> str:
	"""«es-MX,es;q=0.9» and «es_MX» → «es»; «» when nothing is named."""
	first = (language or "").split(",", 1)[0].split(";", 1)[0].strip().lower()
	return re.split(r"[-_]", first, maxsplit=1)[0]


def without_token(body: bytes, token: str) -> bytes:
	"""The page with the layout's token emptied. A guest's token guards nothing: no session holds it."""
	if not token:
		return body
	token = token.encode()
	return body.replace(_TOKEN_SLOT % token, _TOKEN_SLOT % b"")


def own_address(page: Page, answer: Answer) -> bool:
	"""Whether the page was asked for by its address, spelled the one way that is kept."""
	# A cache keeps a copy per spelling (`/page%20`, `/pag%65`), and taking a page down purges one.
	address = "/" + page.route
	return bool(page.route) and answer.path == address and answer.target in ("", quote(address))


def refusal(answer: Answer) -> str:
	"""Why this answer stays as it is; «» when a shared cache may keep `without_token(body)`."""
	# Every doubt is a refusal: what a shared cache keeps, it shows to strangers.
	page = answer.page
	if page is None:
		return "no page"
	body = without_token(answer.body, answer.token)
	checks = (
		(answer.method != "GET", "method"),
		(answer.query, "query"),
		(answer.credentials, "credentials"),
		(answer.user != "Guest", "signed in"),
		(answer.status != 200, "status"),
		(not answer.html, "not a page"),
		(not own_address(page, answer), "another address"),
		(not page.published, "unpublished"),
		(not page.leaf, "not a leaf"),
		(not page.space_published, "space unpublished"),
		(not page.guest_reads, "space not public"),
		# One copy per address: it must be in the language the reader's browser asks for first,
		# which is also all a cache rule can read.
		(not primary(answer.language) or primary(answer.language) != primary(answer.accept_language), "language"),
		(bool(answer.token) and answer.token.encode() in body, "token"),
		(bool(_TOKEN_LEFT.search(body)), "token"),
		(bool(_POSTING_FORM.search(body)), "form"),
	)
	for refused, reason in checks:
		if refused:
			return reason
	return ""
