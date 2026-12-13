"""Courses shipped with the app: the Markdown files of `cursos/<course>/`, in the layout the git sync reads."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

import yaml

COURSES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cursos")
LANDING = "README.md"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
PAGE_LINK = re.compile(r"(\]\()([a-z0-9-]+)\.md((?:#[^)\s]*)?\))")


class CourseError(ValueError):
    """A course file that cannot be published as it is."""


@dataclass(frozen=True)
class Page:
    title: str
    slug: str
    order: int
    published: bool
    body: str


@dataclass(frozen=True)
class Course:
    title: str
    slug: str
    pages: tuple[Page, ...]


def names() -> list[str]:
    return sorted(
        d
        for d in os.listdir(COURSES_DIR)
        if os.path.isdir(os.path.join(COURSES_DIR, d))
    )


def read(course: str) -> Course:
    """The course's landing and its pages in reading order; CourseError names the file that is wrong."""
    if not NAME.fullmatch(course or "") or course not in names():
        raise CourseError(f"Unknown course: {course}")
    folder = os.path.join(COURSES_DIR, course)
    landing, _body = _split(os.path.join(folder, LANDING))
    if landing["slug"] != course:
        raise CourseError(f"{course}/{LANDING}: slug must be {course}")
    pages = [
        _page(folder, name)
        for name in sorted(os.listdir(folder))
        if name.endswith(".md") and name != LANDING
    ]
    for key in ("slug", "order", "title"):
        values = [getattr(page, key) for page in pages]
        if len(set(values)) != len(values):
            raise CourseError(f"{course}: two pages share a {key}")
    if not pages:
        raise CourseError(f"{course}: no pages")
    return Course(
        landing["title"], course, tuple(sorted(pages, key=lambda page: page.order))
    )


def _split(path: str) -> tuple[dict, str]:
    with open(path, encoding="utf-8") as handle:
        raw = handle.read()
    where = "/".join(path.split(os.sep)[-2:])
    match = FRONT_MATTER.match(raw)
    meta = yaml.safe_load(match.group(1)) if match else None
    if not isinstance(meta, dict):
        raise CourseError(f"{where}: no front matter")
    if not isinstance(meta.get("title"), str) or not meta["title"].strip():
        raise CourseError(f"{where}: no title")
    if not NAME.fullmatch(str(meta.get("slug") or "")):
        raise CourseError(f"{where}: slug must be lower-case words joined by hyphens")
    if type(meta.get("order")) is not int or meta["order"] < 1:
        raise CourseError(f"{where}: order must be a whole number from 1")
    if type(meta.get("published")) is not bool:
        raise CourseError(f"{where}: published must be true or false")
    return meta, raw[match.end() :].strip()


def _page(folder: str, filename: str) -> Page:
    meta, body = _split(os.path.join(folder, filename))
    where = f"{os.path.basename(folder)}/{filename}"
    if meta["slug"] != filename[: -len(".md")]:
        raise CourseError(f"{where}: the file is named after its slug")
    if body.splitlines()[:1] != [f"# {meta['title']}"]:
        raise CourseError(f"{where}: the page starts with its title as a heading")
    return Page(
        meta["title"].strip(), meta["slug"], meta["order"], meta["published"], body
    )


def linked(body: str) -> list[str]:
    """The slugs of the course pages a page links to."""
    return [match.group(2) for match in PAGE_LINK.finditer(body)]


def with_routes(body: str, routes: dict[str, str]) -> str:
    """The page with its links to sibling files pointed at their wiki routes."""

    def route(match: re.Match) -> str:
        slug = match.group(2)
        if slug not in routes:
            raise CourseError(
                f"A page links to {slug}.md, which the course does not have"
            )
        return f"{match.group(1)}/{routes[slug].lstrip('/')}{match.group(3)}"

    return PAGE_LINK.sub(route, body)
