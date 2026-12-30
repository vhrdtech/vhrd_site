"""Fetch the product facts of Portwright for /portwright: target/facts/portwright.json (AGENTS.md "Product facts").

Usage: python3 tools/facts.py

The facts are written once, in spec/*.kdl of the portwright repository. This runs `glossator facts export` over them
and leaves one JSON document that the templates read (templates/facts.html). Both sides are pinned by commit in
data/portwright.toml, [source]: the portwright commit the facts come from, and the glossator commit that reads them.
A git commit is a hash of its content, so the same pins always give the same document.

glossator is built from source at its pin into target/facts/ (about a minute, the first time and after a bump); the
facts are a sparse, shallow fetch. When the document already comes from these pins, nothing runs and no network is
needed. Standard library only: the Deploy workflow runs it as it is. RUSTUP_TOOLCHAIN picks the toolchain there.
"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "target/facts"
OUT = WORK / "portwright.json"
PINS = WORK / "portwright.pins"
# The version of the export format that templates/facts.html is written for (glossator_facts docs/export.md).
FORMAT = 1


def run(*cmd, cwd=ROOT):
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def pinned(source, key):
    commit = source[key]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        sys.exit(f"facts: {key} in data/portwright.toml is not a full commit: {commit}")
    return commit


def glossator(source):
    """The glossator binary at its pinned commit, built when it is not there yet."""
    commit = pinned(source, "glossator_commit")
    root = WORK / f"glossator-{commit[:12]}"
    binary = root / "bin/glossator"
    if not binary.is_file():
        print(f"facts: building glossator {source['glossator']} ({commit[:12]}), about a minute")
        run("cargo", "install", "--locked", "--quiet", "--git", source["glossator_repo"], "--rev", commit, "--root", root,
            "glossator_cli")
    return binary


def checkout(source):
    """The fact files at the pinned portwright commit, and nothing else of that repository."""
    commit = pinned(source, "portwright_commit")
    folder = WORK / "portwright"
    if not (folder / ".git").is_dir():
        folder.mkdir(parents=True, exist_ok=True)
        run("git", "init", "--quiet", cwd=folder)
        run("git", "sparse-checkout", "set", "--no-cone", "/spec/", "/.glossator/", cwd=folder)
    run("git", "fetch", "--quiet", "--depth", "1", "--filter=blob:none", source["portwright_repo"], commit, cwd=folder)
    run("git", "checkout", "--quiet", "--force", "--detach", commit, cwd=folder)
    return folder


def main():
    source = tomllib.loads((ROOT / "data/portwright.toml").read_text())["source"]
    pins = f"glossator {pinned(source, 'glossator_commit')}\nportwright {pinned(source, 'portwright_commit')}\n"
    if OUT.is_file() and PINS.is_file() and PINS.read_text() == pins:
        return
    WORK.mkdir(parents=True, exist_ok=True)
    PINS.unlink(missing_ok=True)
    tool = glossator(source)
    run(tool, "facts", "export", "--out", OUT, cwd=checkout(source))
    facts = json.loads(OUT.read_text())
    if facts["version"] != FORMAT:
        sys.exit(f"facts: the export has format {facts['version']}, templates/facts.html reads {FORMAT}")
    PINS.write_text(pins)
    print(f"facts: {facts['product']} rev {facts['rev']} from portwright {source['portwright_commit'][:12]}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f"facts: {' '.join(e.cmd[:3])} failed with exit code {e.returncode}")
