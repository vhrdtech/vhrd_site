"""Write the short links of data/redirects.toml into a build: vhrd.tech/NAME leads to another site.

Usage: python3 tools/redirects.py DIR

Standard library only: the deploy workflow runs it with the runner's python3, without uv.

Each link becomes DIR/NAME/index.html, a page that sends the browser on at once (a refresh after 0 seconds, which
search engines take as a permanent redirect) and shows a plain link if the browser does not follow. The server needs
no change for a new link. Nothing is written when a line is wrong or a name is already a page of the build.
"""

import html
import re
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

LINKS = Path(__file__).resolve().parent.parent / "data/redirects.toml"
NAME = re.compile(r"[a-z0-9]+([._-][a-z0-9]+)*(/[a-z0-9]+([._-][a-z0-9]+)*)*")
PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<title>{text}</title>
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url={url}">
</head>
<body><p>This page is at <a href="{url}">{text}</a>.</p></body>
</html>
"""


def links(file=None):
    """The short links, name to address."""
    return tomllib.loads((file or LINKS).read_text())["links"]


def page(url):
    """The page that leads to url."""
    text = url.removeprefix("https://").rstrip("/")
    return PAGE.format(url=html.escape(url), text=html.escape(text))


def problems(table, folder, rules=()):
    """What is wrong with the links, one line each. folder is the build, rules are deploy/redirects.map's patterns."""
    out = []
    for name, url in table.items():
        if not NAME.fullmatch(name):
            out.append(f"{name!r}: a name has lowercase letters, digits, and - . _ or / between them")
            continue
        parts = urlsplit(url) if isinstance(url, str) else None
        if not parts or parts.scheme != "https" or not parts.hostname or re.search(r"[\s\x00-\x1f]", url):
            out.append(f"{name}: {url!r} is not a full https:// address")
        elif parts.hostname in ("vhrd.tech", "www.vhrd.tech"):
            out.append(f"{name}: {url} is on this site; such a redirect goes into deploy/redirects.map")
        file = folder / name / "index.html"
        if (folder / name).is_file() or (file.is_file() and not is_link(file)):
            out.append(f"{name}: /{name}/ is a page of the site already")
        if any(pattern.search(path) for pattern in rules for path in (f"/{name}", f"/{name}/")):
            out.append(f"{name}: deploy/redirects.map already redirects /{name}")
    return out


def is_link(file):
    """Whether the page is one this tool wrote (the build is being written again)."""
    return '<meta http-equiv="refresh" content="0; url=https://' in file.read_text()


def write(table, folder):
    """The page of each link into the build."""
    for name, url in table.items():
        (folder / name).mkdir(parents=True, exist_ok=True)
        (folder / name / "index.html").write_text(page(url))


def main():
    if len(sys.argv) != 2 or not (Path(sys.argv[1]) / "index.html").is_file():
        sys.exit("usage: python3 tools/redirects.py DIR (a build with its index.html)")
    from check_live import redirect_map

    folder, table = Path(sys.argv[1]), links()
    found = problems(table, folder, [pattern for pattern, _ in redirect_map()])
    for line in found:
        print(f"FAIL {LINKS.name}: {line}", file=sys.stderr)
    if found:
        sys.exit(1)
    write(table, folder)
    for name, url in table.items():
        print(f"/{name} -> {url}")


if __name__ == "__main__":
    main()
