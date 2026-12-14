import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import getseries

from wiki_press import help_paths, help_routes

SERIES = "WHM-"
DIGITS = 5


class WikiHelpMapping(Document):
	def autoname(self):
		# The rows shipped with the app arrive with their numbers, which the counter never counted:
		# a number already taken is passed over.
		while True:
			name = SERIES + getseries(SERIES, DIGITS)
			if not frappe.db.exists("Wiki Help Mapping", name):
				self.name = name
				return

	def validate(self):
		self.wiki_route = (self.wiki_route or "").strip("/ ")
		self.context_key = (self.context_key or "").strip()
		if self.context_type in help_routes.PREFIX_TYPES and self.context_key != help_routes.ANY:
			path = help_paths.clean(self.context_key)
			if not path:
				frappe.throw(
					_("Write the start of the screen's address, beginning with /: for example /crm/equipo."),
					title=_("That is not an address of the system"),
				)
			self.context_key = path
		if frappe.db.exists(
			"Wiki Help Mapping",
			{
				"context_type": self.context_type,
				"context_key": self.context_key,
				"enabled": 1,
				"name": ("!=", self.name),
			},
		) and self.enabled:
			frappe.throw(
				f"An enabled mapping for {self.context_type} / {self.context_key} already exists"
			)

	def on_update(self):
		help_routes.clear_cache()

	def on_trash(self):
		help_routes.clear_cache()
