"""The lookup addresses of a screen. No site needed."""

import unittest

from wiki_press import help_paths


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


if __name__ == "__main__":
	unittest.main()
