"""The courses shipped with the app, read without a site: their files, links, wording and the exam's sums."""

import os
import re
import tempfile
import unittest
from unittest.mock import patch

import yaml

from wiki_press import course_pages

CERTIFICATION = "certificacion-partners"
LESSONS = [
    "como-funciona-la-certificacion",
    "leccion-1-que-es-muelle",
    "leccion-2-poner-en-marcha-un-negocio",
    "leccion-3-cobro-y-facturacion",
    "leccion-4-soporte-y-escalamiento",
    "examen-practico",
]
# Words of the people who build the system; a partner or a shop owner should never meet them.
ENGINEERING = re.compile(
    r"\b(?:doctype|frappe|erpnext|json|webhook|endpoint|backend|frontend|api|bench|hash|token|"
    r"lane|spec|lab|staging|deploy|script|query|log|bug|commit|branch|repo|servidor de pruebas)\b"
    r"|\b[a-z]+_[a-z_]+\b|\b\w+\.(?:py|js|json|md|csv)\b",
    re.I,
)
EXAM_ROW = re.compile(r"^\| ([A-E])(\d+) \| (.+?) \| ?(Sí)? ?\|$", re.M)
AREA_ROW = re.compile(r"^\| ([A-E])\. .+? \| (\d+) \| (\d+) \|$", re.M)


def prose(body: str) -> str:
    """The page as a reader sees it: without link targets."""
    return re.sub(r"\]\([^)]*\)", "]", body)


class TestShippedCourses(unittest.TestCase):
    def test_every_course_reads(self):
        self.assertIn(CERTIFICATION, course_pages.names())
        for name in course_pages.names():
            course = course_pages.read(name)
            self.assertEqual(
                [page.order for page in course.pages],
                list(range(1, len(course.pages) + 1)),
                name,
            )

    def test_the_certification_course_has_its_lessons_and_exam(self):
        course = course_pages.read(CERTIFICATION)
        self.assertEqual(course.title, "Certificación de partners")
        self.assertEqual([page.slug for page in course.pages], LESSONS)
        self.assertTrue(all(page.published for page in course.pages))
        for page in course.pages[1:5]:
            for part in (
                "## Lo que vas a aprender",
                "## Practica",
                "## Comprueba lo que aprendiste",
            ):
                self.assertIn(part, page.body, page.slug)

    def test_the_files_are_what_a_publish_writes(self):
        folder = os.path.join(course_pages.COURSES_DIR, CERTIFICATION)
        for page in course_pages.read(CERTIFICATION).pages:
            with open(
                os.path.join(folder, f"{page.slug}.md"), encoding="utf-8"
            ) as handle:
                raw = handle.read()
            meta = yaml.safe_dump(
                {
                    "title": page.title,
                    "slug": page.slug,
                    "order": page.order,
                    "published": page.published,
                },
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            )
            self.assertTrue(raw.startswith(f"---\n{meta}---\n\n"), page.slug)

    def test_links_between_pages_resolve(self):
        course = course_pages.read(CERTIFICATION)
        slugs = {page.slug for page in course.pages}
        routes = {slug: f"manual-x/{CERTIFICATION}/{slug}" for slug in slugs}
        for page in course.pages:
            self.assertLessEqual(set(course_pages.linked(page.body)), slugs, page.slug)
            self.assertNotIn(
                ".md", prose(course_pages.with_routes(page.body, routes)), page.slug
            )
        overview = course_pages.with_routes(course.pages[0].body, routes)
        self.assertEqual(
            set(course_pages.linked(course.pages[0].body)),
            slugs - {course.pages[0].slug},
        )
        self.assertIn(f"](/manual-x/{CERTIFICATION}/examen-practico)", overview)
        self.assertNotIn(".md)", overview)

    def test_a_link_to_a_missing_page_is_refused(self):
        with self.assertRaises(course_pages.CourseError):
            course_pages.with_routes(
                "ve a [otra](no-existe.md)", {"examen-practico": "x/examen-practico"}
            )
        self.assertEqual(
            course_pages.with_routes(
                "[a](examen-practico.md#como-se-califica) y [b](https://example.com/x.md)",
                {"examen-practico": "/m/c/examen-practico"},
            ),
            "[a](/m/c/examen-practico#como-se-califica) y [b](https://example.com/x.md)",
        )

    def test_the_wording_is_for_partners(self):
        for page in course_pages.read(CERTIFICATION).pages:
            text = prose(page.body)
            self.assertEqual(ENGINEERING.findall(text), [], page.slug)
            self.assertNotIn("usted", text.lower(), page.slug)

    def test_no_figure_that_the_programme_page_owns(self):
        for page in course_pages.read(CERTIFICATION).pages:
            self.assertIsNone(
                re.search(r"\d\s?%|\$\s?\d|\bMXN\b", page.body), page.slug
            )

    def test_the_exam_adds_up(self):
        exam = course_pages.read(CERTIFICATION).pages[-1].body
        rows = EXAM_ROW.findall(exam)
        areas = {
            area: (int(points), int(required))
            for area, points, required in AREA_ROW.findall(exam)
        }
        self.assertEqual(sorted(areas), ["A", "B", "C", "D", "E"])
        for area, (points, required) in areas.items():
            mine = [row for row in rows if row[0] == area]
            self.assertEqual(
                [int(row[1]) for row in mine], list(range(1, points + 1)), area
            )
            self.assertEqual(sum(1 for row in mine if row[3]), required, area)
        total, required = len(rows), sum(1 for row in rows if row[3])
        self.assertEqual((total, required), (25, 11))
        self.assertIn(f"| **Total** | **{total}** | **{required}** |", exam)
        self.assertIn(f"Cumples los **{required} puntos indispensables**", exam)
        passing = int(
            re.search(r"al menos \*\*(\d+) de los (\d+) puntos\*\*", exam).group(1)
        )
        self.assertIn(f"**{passing} de los {total} puntos**", exam)
        self.assertTrue(required <= passing < total)
        self.assertEqual(len({row[2] for row in rows}), total)


class TestCourseFiles(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="wiki_press_cursos_")
        self.addCleanup(
            lambda: __import__("shutil").rmtree(self.root, ignore_errors=True)
        )
        point = patch.object(course_pages, "COURSES_DIR", self.root)
        point.start()
        self.addCleanup(point.stop)
        self.write("README.md", "title: Curso\nslug: curso\norder: 1\npublished: true")
        self.write(
            "uno.md",
            "title: Uno\nslug: uno\norder: 1\npublished: true",
            "# Uno\n\nhola",
        )
        self.write(
            "dos.md",
            "title: Dos\nslug: dos\norder: 2\npublished: false",
            "# Dos\n\nve a [uno](uno.md)",
        )

    def write(self, name, meta, body="", course="curso"):
        os.makedirs(os.path.join(self.root, course), exist_ok=True)
        with open(
            os.path.join(self.root, course, name), "w", encoding="utf-8"
        ) as handle:
            handle.write(f"---\n{meta}\n---\n\n{body}\n" if meta is not None else body)

    def test_a_course_reads_in_order(self):
        course = course_pages.read("curso")
        self.assertEqual((course.title, course.slug), ("Curso", "curso"))
        self.assertEqual(
            [(page.slug, page.order, page.published) for page in course.pages],
            [("uno", 1, True), ("dos", 2, False)],
        )
        self.assertEqual(course.pages[0].body, "# Uno\n\nhola")

    def test_files_that_cannot_be_published(self):
        broken = {
            "no front matter": ("tres.md", None, "# Tres"),
            "a thematic break is not front matter": ("tres.md", "solo texto", "# Tres"),
            "no title": ("tres.md", "slug: tres\norder: 3\npublished: true", "# Tres"),
            "a slug with capitals": (
                "Tres.md",
                "title: Tres\nslug: Tres\norder: 3\npublished: true",
                "# Tres",
            ),
            "a slug that is not the file": (
                "tres.md",
                "title: Tres\nslug: otro\norder: 3\npublished: true",
                "# Tres",
            ),
            "an order that is text": (
                "tres.md",
                "title: Tres\nslug: tres\norder: tres\npublished: true",
                "# Tres",
            ),
            "an order of zero": (
                "tres.md",
                "title: Tres\nslug: tres\norder: 0\npublished: true",
                "# Tres",
            ),
            "published as a word": (
                "tres.md",
                "title: Tres\nslug: tres\norder: 3\npublished: luego",
                "# Tres",
            ),
            "an order used twice": (
                "tres.md",
                "title: Tres\nslug: tres\norder: 2\npublished: true",
                "# Tres",
            ),
            "a title used twice": (
                "tres.md",
                "title: Uno\nslug: tres\norder: 3\npublished: true",
                "# Uno",
            ),
            "a page that does not start with its title": (
                "tres.md",
                "title: Tres\nslug: tres\norder: 3\npublished: true",
                "Tres",
            ),
        }
        for label, (name, meta, body) in broken.items():
            with self.subTest(label):
                self.write(name, meta, body)
                with self.assertRaises(course_pages.CourseError):
                    course_pages.read("curso")
                os.remove(os.path.join(self.root, "curso", name))
        course_pages.read("curso")

    def test_a_landing_named_after_another_course(self):
        self.write("README.md", "title: Curso\nslug: otro\norder: 1\npublished: true")
        with self.assertRaises(course_pages.CourseError):
            course_pages.read("curso")

    def test_only_a_shipped_course_is_read(self):
        self.write(
            "README.md",
            "title: Vacío\nslug: vacio\norder: 1\npublished: true",
            course="vacio",
        )
        for name in ("", "no-existe", "../curso", "curso/..", "Curso", "/etc", "vacio"):
            with self.subTest(name):
                with self.assertRaises(course_pages.CourseError):
                    course_pages.read(name)


if __name__ == "__main__":
    unittest.main()
