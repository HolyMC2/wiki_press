"""The addresses a screen is looked up under, longest first. No site needed."""

MAX_LENGTH = 512
MAX_SEGMENTS = 12


def clean(path) -> str:
	"""«/crm/equipo/persona/x/?tab=1#top» → «/crm/equipo/persona/x»; «» for what is no path of a site."""
	path = str(path or "").strip()
	for mark in ("#", "?"):
		path = path.split(mark, 1)[0]
	if not path.startswith("/") or path.startswith("//") or len(path) > MAX_LENGTH:
		return ""
	segments = [segment for segment in path.split("/") if segment]
	if not segments or any(segment in (".", "..") for segment in segments):
		return ""
	return "/" + "/".join(segments)


def prefixes(path) -> list[str]:
	"""«/crm/equipo/persona/x» → itself, «/crm/equipo/persona», «/crm/equipo», «/crm»: whole segments, the first twelve."""
	segments = clean(path).split("/")[1:][:MAX_SEGMENTS]
	return ["/" + "/".join(segments[:n]) for n in range(len(segments), 0, -1)]
