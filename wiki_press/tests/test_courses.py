"""A shipped course goes into a Wiki Space as drafts, publishes on request, and builds as wiki pages and as a book."""

from dataclasses import replace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from wiki_press import course_pages, courses
from wiki_press.queries import walk_space_tree

COURSE = "certificacion-partners"


def _space(roles=("Guest",)):
    suffix = frappe.generate_hash(length=6)
    root = frappe.get_doc(
        {
            "doctype": "Wiki Document",
            "title": f"Manual {suffix}",
            "is_group": 1,
            "is_published": 1,
        }
    ).insert()
    return frappe.get_doc(
        {
            "doctype": "Wiki Space",
            "space_name": f"Manual {suffix}",
            "route": f"manual-{suffix}",
            "is_published": 1,
            "root_group": root.name,
            "roles": [{"role": role, "permission_level": "Read"} for role in roles],
        }
    ).insert()


class TestCourseInstall(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        self.space = _space()
        self.course = course_pages.read(COURSE)

    def pages(self, group):
        return frappe.get_all(
            "Wiki Document",
            filters={"parent_wiki_document": group, "is_group": 0},
            fields=[
                "name",
                "title",
                "slug",
                "route",
                "sort_order",
                "is_published",
                "content",
            ],
            order_by="sort_order asc",
        )

    def test_a_course_arrives_as_drafts(self):
        out = courses.install(COURSE, self.space.route)
        slugs = [page.slug for page in self.course.pages]
        self.assertEqual(
            (out["created"], out["updated"], out["unchanged"]), (slugs, [], [])
        )
        self.assertEqual(out["route"], f"{self.space.route}/{COURSE}")
        group = frappe.get_doc("Wiki Document", out["group"])
        self.assertEqual(
            (group.title, group.is_group, group.is_published), (self.course.title, 1, 0)
        )
        rows = self.pages(out["group"])
        self.assertEqual([row.slug for row in rows], slugs)
        self.assertEqual(
            [row.title for row in rows], [page.title for page in self.course.pages]
        )
        self.assertEqual(
            [row.route for row in rows],
            [f"{self.space.route}/{COURSE}/{slug}" for slug in slugs],
        )
        self.assertEqual({row.is_published for row in rows}, {0})
        self.assertEqual(walk_space_tree(self.space.name), [])

    def test_installing_again_changes_nothing(self):
        first = courses.install(COURSE, self.space.route)
        before = {row.name: row.content for row in self.pages(first["group"])}
        again = courses.install(COURSE, self.space.route)
        self.assertEqual(again["group"], first["group"])
        self.assertEqual((again["created"], again["updated"]), ([], []))
        self.assertEqual(again["unchanged"], first["created"])
        self.assertEqual(
            {row.name: row.content for row in self.pages(first["group"])}, before
        )
        groups = frappe.get_all(
            "Wiki Document",
            filters={"parent_wiki_document": self.space.root_group, "is_group": 1},
        )
        self.assertEqual(len(groups), 1)

    def test_publishing_and_then_editing(self):
        drafts = courses.install(COURSE, self.space.route)
        live = courses.install(COURSE, self.space.route, publish=1)
        self.assertEqual((live["created"], live["updated"]), ([], drafts["created"]))
        self.assertEqual({row.is_published for row in self.pages(live["group"])}, {1})
        self.assertEqual(
            frappe.db.get_value("Wiki Document", live["group"], "is_published"), 1
        )
        tree = walk_space_tree(self.space.name)
        self.assertEqual(
            [row["title"] for row in tree],
            [self.course.title, *[p.title for p in self.course.pages]],
        )

        with self.subTest("a later install without publish keeps the pages public"):
            courses.install(COURSE, self.space.route)
            self.assertEqual(
                {row.is_published for row in self.pages(live["group"])}, {1}
            )

        with self.subTest("one page edited in the course updates that page alone"):
            first = self.course.pages[0]
            edited = replace(
                self.course,
                pages=(
                    replace(first, body=first.body + "\n\nUna línea más."),
                    *self.course.pages[1:],
                ),
            )
            with patch.object(course_pages, "read", return_value=edited):
                out = courses.install(COURSE, self.space.route)
            self.assertEqual((out["created"], out["updated"]), ([], [first.slug]))
            self.assertTrue(
                self.pages(live["group"])[0].content.endswith("Una línea más.")
            )

    def test_links_between_pages_point_at_their_routes(self):
        out = courses.install(COURSE, self.space.route, publish=1)
        rows = self.pages(out["group"])
        routes = {row.route for row in rows}
        linked = 0
        for row in rows:
            self.assertNotIn(".md)", row.content, row.slug)
            for slug in course_pages.linked(self.course.pages[rows.index(row)].body):
                self.assertIn(f"](/{self.space.route}/{COURSE}/{slug})", row.content)
                self.assertIn(f"{self.space.route}/{COURSE}/{slug}", routes)
                linked += 1
        self.assertGreater(linked, 5)

    def test_where_a_course_cannot_go(self):
        with self.assertRaises(frappe.ValidationError):
            courses.install(COURSE, "no-such-space-route")
        with self.assertRaises(course_pages.CourseError):
            courses.install("no-such-course", self.space.route)
        frappe.get_doc(
            {
                "doctype": "Wiki Pull Source",
                "space": self.space.name,
                "enabled": 1,
                "remote_url": "file:///home/frappe/frappe-bench/sites/hub.git",
                "branch": "main",
            }
        ).insert()
        with self.assertRaises(frappe.ValidationError):
            courses.install(COURSE, self.space.route)
        self.assertEqual(
            frappe.get_all(
                "Wiki Document", filters={"parent_wiki_document": self.space.root_group}
            ),
            [],
        )


class TestCourseBuilds(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        self.space = _space()
        self.course = course_pages.read(COURSE)
        self.out = courses.install(COURSE, self.space.route, publish=1)

    def test_every_page_renders_for_a_visitor(self):
        names = frappe.get_all(
            "Wiki Document",
            filters={"parent_wiki_document": self.out["group"]},
            pluck="name",
            order_by="sort_order asc",
        )
        frappe.set_user("Guest")
        self.addCleanup(frappe.set_user, "Administrator")
        for name, page in zip(names, self.course.pages, strict=True):
            context = frappe.get_doc("Wiki Document", name).get_web_context()
            html = context["rendered_content"]
            self.assertEqual(context["title"], page.title)
            self.assertIn("<h2", html, page.slug)
            self.assertNotIn("---", html[:20], page.slug)
            self.assertNotIn("| --- |", html, page.slug)
        exam = frappe.get_doc("Wiki Document", names[-1]).get_web_context()[
            "rendered_content"
        ]
        self.assertEqual(exam.count("<table"), 6)
        self.assertIn("Indispensable", exam)

    def test_a_draft_is_not_shown_to_a_visitor(self):
        other = _space()
        drafts = courses.install(COURSE, other.route)
        name = frappe.db.get_value(
            "Wiki Document", {"parent_wiki_document": drafts["group"]}, "name"
        )
        frappe.set_user("Guest")
        self.addCleanup(frappe.set_user, "Administrator")
        with self.assertRaises(frappe.DoesNotExistError):
            frappe.get_doc("Wiki Document", name).get_web_context()

    def test_the_course_builds_as_a_book(self):
        from wiki_press.builder import build
        from wiki_press.builder.html_builder import assemble_book_html

        book = frappe.get_doc(
            {
                "doctype": "Wiki Book",
                "title": f"Curso {frappe.generate_hash(length=6)}",
                "space": self.space.name,
                "root_document": self.out["group"],
                "include_toc": 1,
            }
        ).insert()
        docs = walk_space_tree(self.space.name, self.out["group"])
        self.assertEqual(
            [doc["title"] for doc in docs], [page.title for page in self.course.pages]
        )
        html = assemble_book_html(book, docs)
        for page in self.course.pages:
            self.assertIn(frappe.utils.escape_html(page.title), html)
        self.assertGreaterEqual(html.count("<table"), 8)
        self.assertNotIn(".md&quot;", html)
        self.assertNotIn('.md"', html)
        result = build(book.name, force=True)
        self.assertFalse(result["unchanged"])
        self.assertTrue(result["file_url"].endswith(".pdf"))
        book.reload()
        self.assertFalse(book.last_build_error)
