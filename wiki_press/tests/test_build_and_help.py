
import frappe
from frappe.tests.utils import FrappeTestCase


def _space(route_prefix, roles):
	suffix = frappe.generate_hash(length=6)
	root = frappe.get_doc(
		{"doctype": "Wiki Document", "title": f"R {suffix}", "is_group": 1, "is_published": 1}
	).insert()
	sp = frappe.get_doc(
		{
			"doctype": "Wiki Space",
			"space_name": f"S {suffix}",
			"route": f"{route_prefix}-{suffix}",
			"is_published": 1,
			"root_group": root.name,
			"roles": [{"role": r, "permission_level": "Read"} for r in roles],
		}
	).insert()
	page = frappe.get_doc(
		{"doctype": "Wiki Document", "title": f"P {suffix}", "is_published": 1,
		 "parent_wiki_document": root.name, "content": "# P\n\ncuerpo\n"}
	).insert()
	return sp, page


class TestBuildErrorSurface(FrappeTestCase):
	def test_build_job_records_error_and_leaves_state(self):
		import wiki_press.builder as builder

		sp, _ = _space("berr", [])
		book = frappe.get_doc(
			{"doctype": "Wiki Book", "title": f"B {frappe.generate_hash(length=6)}", "space": sp.name}
		).insert()

		orig = builder.render_book_pdf
		builder.render_book_pdf = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
		try:
			with self.assertRaises(RuntimeError):
				builder.build_job(book.name)
		finally:
			builder.render_book_pdf = orig
		book.reload()
		self.assertIn("boom", book.last_build_error or "")
		self.assertFalse(book.last_built_file)


class TestDownloadBookMatrix(FrappeTestCase):
	def test_permission_matrix(self):
		from wiki_press.api import download_book
		from wiki_press.builder import build

		# public space (Guest role), public_download
		pub, _ = _space("dlpub", ["Guest"])
		pub_book = frappe.get_doc(
			{"doctype": "Wiki Book", "title": f"Pub {frappe.generate_hash(length=6)}",
			 "space": pub.name, "public_download": 1}
		).insert()
		build(pub_book.name, force=True)
		self.assertEqual(
			frappe.db.get_value("File", {"attached_to_name": pub_book.name}, "is_private"), 0
		)

		# restricted space, public_download flag set but space NOT guest-readable
		priv, _ = _space("dlpriv", ["System Manager"])
		priv_book = frappe.get_doc(
			{"doctype": "Wiki Book", "title": f"Priv {frappe.generate_hash(length=6)}",
			 "space": priv.name, "public_download": 1}
		).insert()
		build(priv_book.name, force=True)
		# file must be private despite public_download, because space isn't guest-readable
		self.assertEqual(
			frappe.db.get_value("File", {"attached_to_name": priv_book.name}, "is_private"), 1
		)

		frappe.set_user("Guest")
		try:
			download_book(pub_book.name)  # ok
			self.assertTrue(frappe.local.response.get("filecontent"))
			with self.assertRaises(frappe.DoesNotExistError):
				download_book(priv_book.name)
			with self.assertRaises(frappe.DoesNotExistError):
				download_book("WB-99999")
		finally:
			frappe.set_user("Administrator")


class TestHelpUrl(FrappeTestCase):
	def test_wildcard_and_base(self):
		from wiki_press.api import get_help_url

		suffix = frappe.generate_hash(length=6)
		# Storefront Page has no fixture wildcard — own the * mapping here.
		frappe.get_doc(
			{"doctype": "Wiki Help Mapping", "context_type": "Storefront Page",
			 "context_key": "*", "wiki_route": "manual/tienda-en-línea/pedidos-en-línea"}
		).insert()
		# unmapped exact key falls back to the wildcard
		self.assertEqual(
			get_help_url("Storefront Page", f"Nope{suffix}"),
			"/manual/tienda-en-línea/pedidos-en-línea",
		)

		frappe.conf.wiki_help_base_url = "https://wiki.example.com"
		try:
			self.assertEqual(
				get_help_url("Storefront Page", f"Nope{suffix}"),
				"https://wiki.example.com/manual/tienda-en-línea/pedidos-en-línea",
			)
		finally:
			frappe.conf.wiki_help_base_url = None


def _mapping(context_type, context_key, wiki_route, enabled=1):
	return frappe.get_doc(
		{"doctype": "Wiki Help Mapping", "context_type": context_type, "context_key": context_key,
		 "wiki_route": wiki_route, "enabled": enabled}
	).insert()


class TestSpaRouteHelp(FrappeTestCase):
	def setUp(self):
		# a section no shipped row names, so the fixture never answers for these rows
		self.app = f"/t{frappe.generate_hash(length=6)}"

	def test_a_screen_opens_the_page_of_the_longest_row_above_it(self):
		from wiki_press.api import get_help_url

		_mapping("SPA Route", f"{self.app}/equipo", "manual/equipo")
		self.assertEqual(get_help_url("SPA Route", f"{self.app}/equipo/persona/x"), "/manual/equipo")
		self.assertEqual(get_help_url("SPA Route", f"{self.app}/equipo"), "/manual/equipo")
		# the address as the browser has it
		self.assertEqual(get_help_url("SPA Route", f"{self.app}/equipo/persona/x/?tab=pagos#top"), "/manual/equipo")
		# a longer row wins over the shorter one above it, whichever was written first
		_mapping("SPA Route", self.app, "manual/inicio")
		_mapping("SPA Route", f"{self.app}/equipo/prenomina", "manual/prenomina")
		self.assertEqual(get_help_url("SPA Route", f"{self.app}/equipo/prenomina/2026-12"), "/manual/prenomina")
		self.assertEqual(get_help_url("SPA Route", f"{self.app}/equipo/persona/x"), "/manual/equipo")
		self.assertEqual(get_help_url("SPA Route", f"{self.app}/bancos"), "/manual/inicio")
		# whole segments: «…/equipos» is another screen, not a longer «…/equipo»
		self.assertEqual(get_help_url("SPA Route", f"{self.app}/equipos"), "/manual/inicio")

	def test_a_row_switched_off_or_of_another_type_does_not_answer(self):
		from wiki_press import help_routes

		_mapping("SPA Route", f"{self.app}/caja", "manual/caja", enabled=0)
		_mapping("Desk Page", f"{self.app}/caja", "manual/otra")
		self.assertIsNone(help_routes.route("SPA Route", f"{self.app}/caja/turno"))
		# only an address is looked up by its start: other types keep the exact name
		self.assertIsNone(help_routes.route("Desk Page", f"{self.app}/caja/turno"))
		self.assertEqual(help_routes.route("Desk Page", f"{self.app}/caja"), "manual/otra")
		for no_address in ("", None, "crm/equipo", "//otro.example.com/x", f"{self.app}/../app"):
			self.assertIsNone(help_routes.route("SPA Route", no_address), no_address)
		self.assertIsNone(help_routes.route("Tipo que no existe", f"{self.app}/caja"))

	def test_the_address_is_stored_clean_and_a_wrong_one_is_refused(self):
		row = _mapping("SPA Route", f" {self.app}/compras/?x=1 ", "/manual/compras/")
		self.assertEqual((row.context_key, row.wiki_route), (f"{self.app}/compras", "manual/compras"))
		for wrong in ("crm/compras", "https://otro.example.com/crm", "/"):
			with self.assertRaises(frappe.ValidationError, msg=wrong):
				_mapping("SPA Route", wrong, "manual/compras")
		with self.assertRaises(frappe.ValidationError):
			_mapping("SPA Route", f"{self.app}/compras/", "manual/otra")

	def test_the_shipped_rows_answer_for_the_screens_under_them(self):
		import json
		import os

		from wiki_press import help_routes

		path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fixtures", "wiki_help_mapping.json")
		with open(path, encoding="utf-8") as f:
			shipped = {(r["context_type"], r["context_key"]): r["wiki_route"] for r in json.load(f)}
		for key in ("/crm", "/crm/equipo"):
			if not frappe.db.exists("Wiki Help Mapping", {"context_type": "SPA Route", "context_key": key, "enabled": 1}):
				_mapping("SPA Route", key, shipped[("SPA Route", key)])
		self.assertEqual(help_routes.route("SPA Route", "/crm/equipo/persona/x"), shipped[("SPA Route", "/crm/equipo")])
		self.assertEqual(help_routes.route("SPA Route", "/crm/una-pantalla-nueva"), shipped[("SPA Route", "/crm")])
		self.assertNotEqual(shipped[("SPA Route", "/crm/equipo")], shipped[("SPA Route", "/crm")])
		for doctype in ("POS Closing Shift", "POS Opening Shift", "POS Cash Movement", "Purchase Invoice",
				"Payment Entry", "Bank Transaction", "Warranty Claim", "Employee"):
			self.assertTrue(shipped[("DocType", doctype)].startswith("manual/"), doctype)
		# one enabled row per screen, as the DocType's own rule asks
		with open(path, encoding="utf-8") as f:
			self.assertEqual(len(shipped), len(json.load(f)))

	def test_a_row_written_by_hand_takes_a_number_no_shipped_row_has(self):
		import json
		import os

		path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fixtures", "wiki_help_mapping.json")
		with open(path, encoding="utf-8") as f:
			names = [row["name"] for row in json.load(f)]
		taken = "WHM-90001"
		frappe.get_doc(
			{"doctype": "Wiki Help Mapping", "name": taken, "context_type": "SPA Route",
			 "context_key": f"{self.app}/ya-estaba", "wiki_route": "manual/x"}
		).insert(set_name=taken)
		# the counter stands just before the number that is taken
		frappe.db.sql("delete from `tabSeries` where name = %s", ("WHM-",))
		frappe.db.sql("insert into `tabSeries` (name, current) values (%s, %s)", ("WHM-", 90000))
		row = _mapping("SPA Route", f"{self.app}/nueva", "manual/nueva")
		self.assertEqual(row.name, "WHM-90002")
		self.assertNotIn(row.name, names)


class TestHelpRouteForOtherSites(FrappeTestCase):
	def setUp(self):
		self.app = f"/t{frappe.generate_hash(length=6)}"
		_mapping("SPA Route", f"{self.app}/equipo", "manual/equipo")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_a_guest_gets_the_route_and_nothing_else(self):
		from wiki_press.api import help_route

		frappe.set_user("Guest")
		self.assertEqual(help_route("SPA Route", f"{self.app}/equipo/persona/x"), {"route": "manual/equipo"})
		for context_type, key in (
			("SPA Route", f"{self.app}/otra"),
			("SPA Route", ""),
			("Tipo que no existe", f"{self.app}/equipo"),
			("", ""),
			(None, None),
			("SPA Route", "x" * 5000),
		):
			self.assertEqual(help_route(context_type, key), {}, (context_type, key))

	def test_it_is_a_read_by_get_with_a_limit(self):
		from unittest.mock import patch

		from frappe.handler import is_valid_http_method

		from wiki_press import api

		self.assertIn(api.help_route, frappe.guest_methods)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[api.help_route], ["GET"])
		request, address = getattr(frappe.local, "request", None), getattr(frappe.local, "request_ip", None)
		try:
			frappe.local.request = frappe._dict(method="POST")
			with self.assertRaises(frappe.PermissionError):
				is_valid_http_method(api.help_route)
			# one address past its minute's allowance is refused before any lookup
			frappe.local.request = frappe._dict(method="GET")
			frappe.local.request_ip = f"203.0.113.{frappe.generate_hash(length=6)}"
			with patch.object(api, "HELP_ROUTE_LIMIT", 2):
				for _n in range(2):
					self.assertEqual(api.help_route("SPA Route", f"{self.app}/equipo"), {"route": "manual/equipo"})
				with self.assertRaises(frappe.RateLimitExceededError):
					api.help_route("SPA Route", f"{self.app}/equipo")
		finally:
			frappe.local.request, frappe.local.request_ip = request, address
		# the answer for signed-in screens is unchanged: the route under this site's own base
		self.assertEqual(api.get_help_url("SPA Route", f"{self.app}/equipo"), "/manual/equipo")


class TestTagSearchAfterBuild(FrappeTestCase):
	def test_tag_term_found_after_full_index_build(self):
		from wiki.frappe_wiki.doctype.wiki_document.wiki_sqlite_search import WikiSQLiteSearch

		import wiki_press.search  # noqa: F401 — installs the prepare_document patch

		sp, page = _space("tsrch", ["Guest"])
		tag = f"faceta{frappe.generate_hash(length=6)}"
		frappe.get_doc({"doctype": "Wiki Tag", "tag_name": tag}).insert()
		doc = frappe.get_doc("Wiki Document", page.name)
		doc.append("wiki_tags", {"tag": tag})
		doc.flags.ignore_permissions = True
		doc.save()

		# Full rebuild through the UPSTREAM class (what the SPA queries) must
		# include the tag text thanks to the patch.
		search = WikiSQLiteSearch()
		search.build_index()
		res = search.search(tag)
		titles = [r.get("title") for r in res.get("results", [])]
		self.assertIn(page.title, titles)
