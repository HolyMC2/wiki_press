"""Which answers of the manual a shared cache may keep. No site needed."""

import unittest
from dataclasses import replace

from wiki_press import edge_policy

TOKEN = "guest-token-" * 3
LAYOUT = b"<html><script>window.CSRF_TOKEN = '%s';</script><body>%s</body></html>"
# The feedback box of every page: sent by script, it names no address and carries no token.
WIDGET = b'<form @submit.prevent="submit()" class="relative"><textarea name="feedback"></textarea></form>'

PAGE = edge_policy.Page(
	route="manual/caja/cobrar",
	published=True,
	leaf=True,
	space_published=True,
	guest_reads=True,
)
GUEST = edge_policy.Answer(
	method="GET",
	path="/manual/caja/cobrar",
	target="/manual/caja/cobrar",
	query=False,
	credentials=False,
	accept_language="es-MX,es;q=0.9,en;q=0.8",
	user="Guest",
	status=200,
	html=True,
	language="es",
	token=TOKEN,
	body=LAYOUT % (TOKEN.encode(), WIDGET),
	page=PAGE,
)


def body(inner: bytes) -> bytes:
	return LAYOUT % (TOKEN.encode(), inner)


# Each row is one way the answer is not a guest's own public, published page.
NOT_KEPT = {
	"a POST": replace(GUEST, method="POST"),
	"a HEAD": replace(GUEST, method="HEAD"),
	"a search or any other query": replace(GUEST, query=True),
	"an API key or a session cookie": replace(GUEST, credentials=True),
	"a signed-in reader": replace(GUEST, user="ana@example.com"),
	"the administrator": replace(GUEST, user="Administrator"),
	"a redirect": replace(GUEST, status=302),
	"a page that is not found": replace(GUEST, status=404),
	"an error": replace(GUEST, status=500),
	"markdown or JSON": replace(GUEST, html=False),
	"no wiki page was written out": replace(GUEST, page=None),
	"the page of another address": replace(GUEST, path="/manual/caja/otra"),
	"a page with no route": replace(GUEST, path="/", page=replace(PAGE, route="")),
	# One address, one kept copy: a purge of the page's address must leave no other copy behind.
	"the page under its address plus a space": replace(GUEST, path="/manual/caja/cobrar "),
	"the page under its address plus a slash": replace(GUEST, path="/manual/caja/cobrar/"),
	"the page under its address plus slashes and spaces": replace(GUEST, path="/manual/caja/cobrar/ / "),
	"a letter of the address sent encoded": replace(GUEST, target="/manual/caja/cobr%61r"),
	"a slash of the address sent encoded": replace(GUEST, target="/manual/caja%2Fcobrar"),
	"the address with an empty query": replace(GUEST, target="/manual/caja/cobrar?"),
	"an unpublished page": replace(GUEST, page=replace(PAGE, published=False)),
	"a group or an outside link": replace(GUEST, page=replace(PAGE, leaf=False)),
	"an unpublished space, or no space": replace(GUEST, page=replace(PAGE, space_published=False)),
	"a space guests cannot read": replace(GUEST, page=replace(PAGE, guest_reads=False)),
	"a language the browser did not ask for first": replace(GUEST, accept_language="en-US,es;q=0.9"),
	"no language asked for": replace(GUEST, accept_language=""),
	"no language known": replace(GUEST, language="", accept_language=""),
	"the token outside the layout's slot": replace(
		GUEST, body=body(b'<a href="/x?csrf_token=' + TOKEN.encode() + b'">x</a>')
	),
	"a token this request did not mint": replace(GUEST, token=""),
	"a token set for the Desk": replace(GUEST, body=body(b'<script>frappe.csrf_token = "abc123";</script>')),
	"a token field": replace(GUEST, body=body(b'<input type="hidden" name="csrf_token" value="">')),
	"a form that posts": replace(GUEST, body=body(b'<form method="post"><input name="q"></form>')),
	"a form with an address": replace(GUEST, body=body(b"<FORM class=x ACTION='/api/method/x'></FORM>")),
}


class TestEdgePolicy(unittest.TestCase):
	def test_a_guests_public_published_page_is_kept(self):
		self.assertEqual(edge_policy.refusal(GUEST), "")
		for accept in ("es", "ES-mx", "es-419;q=0.8, en"):
			with self.subTest(accept):
				self.assertEqual(edge_policy.refusal(replace(GUEST, accept_language=accept, language="es-MX")), "")

	def test_everything_else_stays_as_it_is(self):
		for case, answer in NOT_KEPT.items():
			with self.subTest(case):
				self.assertNotEqual(edge_policy.refusal(answer), "")

	def test_the_kept_page_carries_no_token(self):
		kept = edge_policy.without_token(GUEST.body, TOKEN)
		self.assertNotIn(TOKEN.encode(), kept)
		self.assertIn(b"window.CSRF_TOKEN = '';", kept)
		self.assertIn(WIDGET, kept)
		self.assertEqual(edge_policy.without_token(GUEST.body, ""), GUEST.body)

	def test_the_lives(self):
		self.assertEqual(edge_policy.PUBLIC, "public, max-age=60")
		self.assertEqual(edge_policy.EDGE_HEADER, "CDN-Cache-Control")
		lives = dict(part.split("=") for part in edge_policy.EDGE.replace(" ", "").split(",") if "=" in part)
		self.assertTrue(edge_policy.EDGE.startswith("public"))
		self.assertLessEqual(int(lives["max-age"]), 600)
		self.assertEqual(int(lives["stale-while-revalidate"]), 24 * 60 * 60)
		self.assertEqual(set(edge_policy.VARY), {"Cookie", "Accept", "Accept-Language"})

	def test_nothing_in_the_lives_forbids_a_stale_copy(self):
		for header in (edge_policy.PUBLIC, edge_policy.EDGE):
			for directive in ("s-maxage", "must-revalidate", "proxy-revalidate", "no-cache", "no-store", "private"):
				with self.subTest(header=header, directive=directive):
					self.assertNotIn(directive, header)

	def test_primary_language(self):
		for given, wanted in (("es-MX,es;q=0.9", "es"), ("es_MX", "es"), (" EN ;q=1", "en"), ("", ""), (None, "")):
			with self.subTest(given):
				self.assertEqual(edge_policy.primary(given), wanted)
