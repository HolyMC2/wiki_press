"""The lookup addresses of a screen. No site needed."""

import json
import pathlib
import unittest

from wiki_press import help_paths

FIXTURE = pathlib.Path(__file__).resolve().parent.parent / "fixtures" / "wiki_help_mapping.json"


class TestHelpPaths(unittest.TestCase):
	def test_clean_keeps_the_path_alone(self):
		for given, wanted in (
			("/crm/equipo/persona/x", "/crm/equipo/persona/x"),
			("/crm/equipo/persona/x/?tab=1#top", "/crm/equipo/persona/x"),
			("  /crm//equipo/ ", "/crm/equipo"),
			("/crm/equipo/María López", "/crm/equipo/María López"),
		):
			with self.subTest(given):
				self.assertEqual(help_paths.clean(given), wanted)

	def test_clean_refuses_what_is_no_path_of_a_site(self):
		for given in (None, "", "/", "crm/equipo", "//otro.example.com/x", "/crm/../app", "/" + "x" * 512):
			with self.subTest(given):
				self.assertEqual(help_paths.clean(given), "")
				self.assertEqual(help_paths.prefixes(given), [])

	def test_prefixes_are_whole_segments_longest_first(self):
		self.assertEqual(
			help_paths.prefixes("/crm/equipo/persona/x?tab=1"),
			["/crm/equipo/persona/x", "/crm/equipo/persona", "/crm/equipo", "/crm"],
		)
		# «/crm/equipos» is another screen, not a longer «/crm/equipo»
		self.assertNotIn("/crm/equipo", help_paths.prefixes("/crm/equipos"))
		deep = "/" + "/".join(str(n) for n in range(40))
		found = help_paths.prefixes(deep)
		self.assertEqual(len(found), help_paths.MAX_SEGMENTS)
		self.assertEqual(found[-1], "/0")

	def test_shipped_spa_routes_point_at_crm_homes_not_mercado(self):
		rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
		names = [row["name"] for row in rows]
		self.assertEqual(len(names), len(set(names)))
		keys = [(row["context_type"], row["context_key"]) for row in rows]
		self.assertEqual(len(keys), len(set(keys)))
		spa = {row["context_key"]: row["wiki_route"] for row in rows if row["context_type"] == "SPA Route"}
		self.assertFalse(any(key == "/mercado" or key.startswith("/mercado/") for key in spa))
		for route in ("/crm/productos", "/crm/productos/precios", "/crm/resultados", "/crm/tiendas"):
			self.assertIn(route, spa)
			self.assertTrue(spa[route].startswith("manual/"), route)
			self.assertEqual(help_paths.clean(route), route)


if __name__ == "__main__":
	unittest.main()
