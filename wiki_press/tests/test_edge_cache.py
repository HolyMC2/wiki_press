"""What leaves the site for a manual page: a guest's public page may be kept by a shared cache, nothing else."""

import tempfile
from unittest.mock import patch

import frappe
from frappe.auth import CookieManager
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request
from werkzeug.wrappers import Response

from wiki_press import edge_cache, edge_policy
from wiki_press.tests.test_public_manual import _first_leaf, _published_space

TOKEN = "guest-token-" * 3
HTML = f"<html><script>window.CSRF_TOKEN = '{TOKEN}';</script><body>Cobrar</body></html>"
READER = "edge_cache_reader@example.com"


def _reader() -> str:
	if not frappe.db.exists("User", READER):
		user = frappe.new_doc("User")
		user.update({"email": READER, "first_name": "Lectora", "send_welcome_email": 0})
		user.insert(ignore_permissions=True)
	return READER


class EdgeCase(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=8)
		before = {key: getattr(frappe.local, key, None) for key in ("request", "cookie_manager", "lang")}
		self.addCleanup(self._restore, before)

	def _restore(self, before):
		frappe.flags.pop(edge_cache._RENDERED, None)
		for key, value in before.items():
			setattr(frappe.local, key, value)
		frappe.set_user("Administrator")

	def space(self, name, guest_read=True):
		space = _published_space(self.suffix, f"ec-{name}", {"Cobrar": "# Cobrar\n"}, guest_read=guest_read)
		return space, _first_leaf(space)

	def arrive(self, path, user="Guest", method="GET", query="", headers=None):
		"""The state a request leaves behind before its page is written out."""
		set_request(
			method=method,
			path=path,
			query_string=query,
			headers={"Accept-Language": "es-MX,es;q=0.9", **(headers or {})},
		)
		frappe.set_user(user)
		frappe.local.lang = "es"
		frappe.session.data.csrf_token = TOKEN
		frappe.flags.pop(edge_cache._RENDERED, None)
		frappe.local.cookie_manager = CookieManager()
		frappe.local.cookie_manager.set_cookie("sid", frappe.session.sid)
		frappe.local.cookie_manager.set_cookie("user_id", user)

	def leave(self, response):
		edge_cache.after_request(response=response, request=frappe.local.request)
		frappe.local.cookie_manager.flush_cookies(response)
		return response

	def send(self, doc, noted=True, status=200, body=HTML, mimetype="text/html", **arrival):
		"""An answer for `doc`'s address, written out by the wiki when `noted`."""
		self.arrive(arrival.pop("path", "/" + doc.route), **arrival)
		if noted:
			edge_cache.note_rendered(doc)
		return self.leave(Response(body, status=status, mimetype=mimetype))

	def written_out(self, doc):
		"""The answer the wiki's own renderer gives for `doc`'s address."""
		from wiki.frappe_wiki.doctype.wiki_document.wiki_document import WikiDocumentRenderer

		# The layout hashes the wiki's built stylesheet, which a site without built assets lacks.
		css = tempfile.NamedTemporaryFile(suffix=".css")
		self.addCleanup(css.close)
		real = frappe.get_app_path

		def path(app, *parts):
			return css.name if (app, *parts) == ("wiki", "public/css/tailwind.css") else real(app, *parts)

		renderer = WikiDocumentRenderer(path=doc.route)
		self.assertTrue(renderer.can_render())
		with patch.object(frappe, "get_app_path", side_effect=path):
			return self.leave(renderer.render())

	def assertKept(self, response):
		self.assertEqual(response.headers.get("Cache-Control"), edge_policy.PUBLIC)
		self.assertEqual(response.headers.get(edge_policy.EDGE_HEADER), edge_policy.EDGE)
		self.assertEqual(response.headers.getlist("Set-Cookie"), [])
		self.assertNotIn(TOKEN, response.get_data(as_text=True))
		self.assertIn("window.CSRF_TOKEN = ''", response.get_data(as_text=True))
		self.assertEqual(response.headers.get("Content-Language"), "es")
		for name in edge_policy.VARY:
			self.assertIn(name, response.vary)

	def assertUntouched(self, response, body=HTML):
		self.assertNotIn("Cache-Control", response.headers)
		self.assertNotIn(edge_policy.EDGE_HEADER, response.headers)
		self.assertNotIn("Content-Language", response.headers)
		self.assertEqual(len(response.headers.getlist("Set-Cookie")), 2)
		self.assertEqual(response.get_data(as_text=True), body)


class TestGuestPublicPage(EdgeCase):
	def test_a_guests_public_page_is_kept_without_cookies_or_token(self):
		_space, doc = self.space("pub")
		self.assertKept(self.send(doc))

	def test_the_page_the_wiki_writes_out_is_kept(self):
		"""The wiki's own layout: its token slot is the one this app empties."""
		_space, doc = self.space("real")
		self.arrive("/" + doc.route)
		response = self.written_out(doc)
		self.assertKept(response)
		self.assertIn("Cobrar", response.get_data(as_text=True))

	def test_the_same_page_for_a_signed_in_reader_is_not(self):
		_space, doc = self.space("real-in")
		self.arrive("/" + doc.route, user=_reader())
		response = self.written_out(doc)
		self.assertNotIn("Cache-Control", response.headers)
		self.assertNotIn(edge_policy.EDGE_HEADER, response.headers)
		self.assertEqual(len(response.headers.getlist("Set-Cookie")), 2)
		self.assertIn(TOKEN, response.get_data(as_text=True))


class TestNotKept(EdgeCase):
	def test_a_signed_in_reader(self):
		_space, doc = self.space("in")
		for user in (_reader(), "Administrator"):
			with self.subTest(user):
				self.assertUntouched(self.send(doc, user=user))

	def test_a_request_with_credentials(self):
		_space, doc = self.space("cred")
		for headers in ({"Authorization": "token a:b"}, {"Cookie": "sid=signed-in"}):
			with self.subTest(list(headers)[0]):
				self.assertUntouched(self.send(doc, headers=headers))
		self.assertKept(self.send(doc, headers={"Cookie": "sid=Guest; user_id=Guest"}))

	def test_a_space_guests_cannot_read(self):
		_space, doc = self.space("priv", guest_read=False)
		self.assertUntouched(self.send(doc))

	def test_a_space_that_stopped_being_public(self):
		space, doc = self.space("was-pub")
		self.assertKept(self.send(doc))
		frappe.set_user("Administrator")
		space.reload()
		space.roles = []
		space.save()
		self.assertUntouched(self.send(doc))

	def test_a_page_whose_own_space_field_names_a_private_space(self):
		_public, doc = self.space("own-pub")
		private, _other = self.space("own-priv", guest_read=False)
		doc.db_set("wiki_space", private.name)
		frappe.clear_document_cache("Wiki Document", doc.name)
		self.assertUntouched(self.send(doc))

	def test_an_unpublished_page(self):
		_space, doc = self.space("unpub")
		doc.is_published = 0
		doc.save()
		self.assertUntouched(self.send(doc))

	def test_an_unpublished_space(self):
		space, doc = self.space("space-unpub")
		space.reload()
		space.is_published = 0
		space.save()
		self.assertUntouched(self.send(doc))

	def test_a_page_of_no_space(self):
		doc = frappe.get_doc(
			{"doctype": "Wiki Document", "title": f"Suelta {self.suffix}", "is_published": 1, "content": "x"}
		).insert()
		self.assertUntouched(self.send(doc))

	def test_a_group(self):
		space, _doc = self.space("group")
		self.assertUntouched(self.send(frappe.get_doc("Wiki Document", space.root_group)))

	def test_a_search_a_post_and_another_address(self):
		_space, doc = self.space("req")
		for case, arrival in {
			"query": {"query": "q=caja"},
			"POST": {"method": "POST"},
			"HEAD": {"method": "HEAD"},
			"another address": {"path": "/" + doc.route + "/otra"},
			"the address with a letter sent encoded": {"path": "/" + doc.route[:-1] + f"%{ord(doc.route[-1]):02x}"},
			"the address with a space after it": {"path": "/" + doc.route + "%20"},
			"another language": {"headers": {"Accept-Language": "en-US,en;q=0.9"}},
		}.items():
			with self.subTest(case):
				self.assertUntouched(self.send(doc, **arrival))

	def test_an_error_a_redirect_and_markdown(self):
		_space, doc = self.space("ans")
		for status in (301, 302, 404, 500):
			with self.subTest(status):
				self.assertUntouched(self.send(doc, status=status))
		self.assertUntouched(self.send(doc, mimetype="text/markdown"))

	def test_a_page_with_a_form_or_a_token(self):
		_space, doc = self.space("form")
		for body in (
			HTML.replace("Cobrar", '<form method="post" action="/api/method/x"></form>'),
			HTML.replace("Cobrar", f'<input type="hidden" name="csrf_token" value="{TOKEN}">'),
			HTML.replace("window.CSRF_TOKEN", "frappe.csrf_token"),
		):
			with self.subTest(body):
				self.assertUntouched(self.send(doc, body=body), body)

	def test_an_answer_the_wiki_did_not_write_out(self):
		_space, doc = self.space("other")
		self.assertUntouched(self.send(doc, noted=False))

	def test_a_page_a_guest_may_not_read_is_never_noted(self):
		_space, doc = self.space("gate", guest_read=False)
		self.arrive("/" + doc.route)
		with self.assertRaises(frappe.DoesNotExistError):
			frappe.get_doc("Wiki Document", doc.name).get_web_context()
		self.assertIsNone(frappe.flags.get(edge_cache._RENDERED))
