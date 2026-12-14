"""Bench-free tests for Redis caching and invalidation in help_routes and git_pull."""

import importlib.util
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

APP_ROOT = Path(__file__).parents[1]


class _FakeCache:
	def __init__(self):
		self.store = {}

	def get_value(self, key):
		return self.store.get(key)

	def set_value(self, key, value, expires_in_sec=None):
		self.store[key] = value

	def delete_value(self, key):
		self.store.pop(key, None)


class _CallbackList:
	def __init__(self):
		self.fns = []

	def add(self, fn):
		self.fns.append(fn)

	def run(self):
		fns, self.fns = self.fns, []
		for fn in fns:
			fn()


def _fake_frappe():
	api = ModuleType("frappe")
	api.cache = _FakeCache()
	api.db = SimpleNamespace(after_commit=_CallbackList(), after_rollback=_CallbackList())
	api.get_all = lambda *_a, **_kw: []
	api.enqueue = lambda *_a, **_kw: None
	api.whitelist = lambda *a, **_kw: a[0] if (a and callable(a[0])) else (lambda fn: fn)
	api.get_meta = lambda _dt: SimpleNamespace(
		get_field=lambda _f: SimpleNamespace(options="DocType\nSPA Route\nStorefront Page")
	)
	utils = ModuleType("frappe.utils")
	utils.now_datetime = lambda: datetime(2026, 12, 13, 12, 0, 0)
	utils.get_datetime = lambda v: v
	utils.add_to_date = lambda dt, minutes=0, hours=0: dt + timedelta(minutes=minutes, hours=hours)
	utils.cint = lambda v=0: int(float(v or 0))
	api.utils = utils
	return api, utils


def _load(alias: str, filename: str, modules: dict):
	spec = importlib.util.spec_from_file_location(alias, APP_ROOT / filename)
	mod = importlib.util.module_from_spec(spec)
	with patch.dict(sys.modules, modules):
		spec.loader.exec_module(mod)
	return mod


class TestHelpRoutesCache(unittest.TestCase):
	def setUp(self):
		self.api, self.utils = _fake_frappe()
		self.rows = [
			SimpleNamespace(context_type="SPA Route", context_key="/crm/equipo", wiki_route="manual/equipo"),
			SimpleNamespace(context_type="SPA Route", context_key="*", wiki_route="manual/inicio"),
		]
		self.db_reads = 0

		def fake_get_all(*_a, **_kw):
			self.db_reads += 1
			return list(self.rows)

		self.api.get_all = fake_get_all
		self.hr = _load("test_hr_mod", "help_routes.py", {"frappe": self.api, "frappe.utils": self.utils})

	def test_caches_lookup_table_across_calls_and_resolves_longest_prefix(self):
		self.assertEqual(self.hr.route("SPA Route", "/crm/equipo/persona/1"), "manual/equipo")
		self.assertEqual(self.hr.route("SPA Route", "/crm/desconocido"), "manual/inicio")
		self.assertIsNone(self.hr.route("DocType", "Unknown"))
		self.assertEqual(self.db_reads, 1)

	def test_route_matches_keys_case_and_whitespace_insensitively(self):
		self.rows = [
			SimpleNamespace(context_type="DocType", context_key="Sales Invoice ", wiki_route="manual/facturas"),
			SimpleNamespace(context_type="SPA Route", context_key="/CRM/Equipo", wiki_route="manual/equipo"),
		]
		self.assertEqual(self.hr.route("DocType", " sales invoice  "), "manual/facturas")
		self.assertEqual(self.hr.route("SPA Route", "/crm/equipo/1"), "manual/equipo")

	def test_clear_cache_invalidates_immediately_and_on_commit_or_rollback(self):
		self.assertEqual(self.hr.route("SPA Route", "/crm/equipo"), "manual/equipo")
		self.assertEqual(self.db_reads, 1)

		self.rows.append(
			SimpleNamespace(context_type="SPA Route", context_key="/crm/equipo/persona", wiki_route="manual/persona")
		)
		self.hr.clear_cache()
		self.assertEqual(self.hr.route("SPA Route", "/crm/equipo/persona/1"), "manual/persona")
		self.assertEqual(self.db_reads, 2)

		# Commit/rollback hooks drop the key again so other workers or rolled-back transactions re-read cleanly.
		self.api.db.after_commit.run()
		self.assertNotIn(self.hr.CACHE_KEY, self.api.cache.store)
		self.assertEqual(self.hr.route("SPA Route", "/crm/equipo/persona/1"), "manual/persona")
		self.assertEqual(self.db_reads, 3)

		self.hr.clear_cache()
		self.api.cache.set_value(self.hr.CACHE_KEY, {"stale": {}})
		self.api.db.after_rollback.run()
		self.assertNotIn(self.hr.CACHE_KEY, self.api.cache.store)


class TestGitPullIdleCache(unittest.TestCase):
	def setUp(self):
		self.api, self.utils = _fake_frappe()
		self.sources = []
		self.db_reads = 0
		self.enqueued = []

		def fake_get_all(*_a, **_kw):
			self.db_reads += 1
			return list(self.sources)

		self.api.get_all = fake_get_all
		self.api.enqueue = lambda method, **kw: self.enqueued.append((method, kw))
		fake_git_repo = ModuleType("wiki_press.git_repo")
		for name in ("_redact", "cat_blob", "ensure_work_clone", "head_sha", "ls_blobs"):
			setattr(fake_git_repo, name, lambda *_a, **_kw: None)
		self.gp = _load(
			"test_gp_mod",
			"git_pull.py",
			{"frappe": self.api, "frappe.utils": self.utils, "wiki_press.git_repo": fake_git_repo},
		)

	def test_caches_empty_sources_and_invalidates_on_change(self):
		self.gp.pull_all_enabled()
		self.gp.pull_all_enabled()
		self.assertEqual(self.db_reads, 1)
		self.assertEqual(self.enqueued, [])

		self.sources.append(SimpleNamespace(name="WPS-1", next_attempt_after=None))
		self.gp.clear_pull_cache()
		self.gp.pull_all_enabled()
		self.assertEqual(self.db_reads, 2)
		self.assertEqual(len(self.enqueued), 1)
		self.assertEqual(self.enqueued[0][1]["source_name"], "WPS-1")


if __name__ == "__main__":
	unittest.main()
