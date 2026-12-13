"""Put a course shipped with the app into a Wiki Space."""

import frappe

from wiki_press import course_pages

DOC = "Wiki Document"


def install(course: str, space: str, publish: int = 0) -> dict:
    """Create or update the course's group and pages in the space with route `space`; new pages are drafts until `publish`."""
    content = course_pages.read(course)
    target = frappe.db.get_value(
        "Wiki Space", {"route": space}, ["name", "root_group"], as_dict=True
    )
    if not target or not target.root_group:
        frappe.throw(f"No Wiki Space with route {space}")
    if frappe.db.exists("Wiki Pull Source", {"space": target.name, "enabled": 1}):
        frappe.throw(
            f"The space {space} is a copy pulled from another site; install the course where it is edited"
        )
    publish = bool(frappe.utils.cint(publish))
    group = _group(content, target.root_group, publish)
    routes = {page.slug: f"{group.route}/{page.slug}" for page in content.pages}
    result = {
        "group": group.name,
        "route": group.route,
        "created": [],
        "updated": [],
        "unchanged": [],
    }
    for page in content.pages:
        outcome = _page(
            page,
            group.name,
            course_pages.with_routes(page.body, routes),
            routes[page.slug],
            publish,
        )
        result[outcome].append(page.slug)
    return result


def _group(content: course_pages.Course, root_group: str, publish: bool):
    name = frappe.db.get_value(
        DOC, {"parent_wiki_document": root_group, "is_group": 1, "slug": content.slug}
    )
    if not name:
        return frappe.get_doc(
            {
                "doctype": DOC,
                "title": content.title,
                "slug": content.slug,
                "is_group": 1,
                "is_published": int(publish),
                "parent_wiki_document": root_group,
            }
        ).insert()
    group = frappe.get_doc(DOC, name)
    if group.title != content.title or (publish and not group.is_published):
        group.title = content.title
        group.is_published = 1 if publish else group.is_published
        group.save()
    return group


def _page(
    page: course_pages.Page, group: str, body: str, route: str, publish: bool
) -> str:
    name = frappe.db.get_value(
        DOC, {"parent_wiki_document": group, "is_group": 0, "slug": page.slug}
    )
    live = int(publish and page.published)
    if not name:
        doc = frappe.get_doc(
            {
                "doctype": DOC,
                "title": page.title,
                "slug": page.slug,
                "content": body,
                "sort_order": page.order,
                "is_published": live,
                "parent_wiki_document": group,
            }
        ).insert()
        if doc.route != route:
            frappe.throw(
                f"The page {page.slug} landed on {doc.route}, not on {route}; its links would break"
            )
        return "created"
    doc = frappe.get_doc(DOC, name)
    wanted = {"title": page.title, "content": body, "sort_order": page.order}
    if live:
        wanted["is_published"] = 1
    if all(doc.get(field) == value for field, value in wanted.items()):
        return "unchanged"
    doc.update(wanted)
    doc.save()
    return "updated"
