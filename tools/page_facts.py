"""Hold /portwright to the product facts (target/facts/portwright.json, AGENTS.md "Product facts"), read from the built
HTML by tools/check_pages.py. Nothing of the export may be missing without a word, and no value may differ:

- every group and table of the export is on the page (`data-group`) or in `not_shown` of data/portwright.toml, not both;
- every fact and every table row of a shown one has its row (`data-fact`), once, and no row is of an unknown fact;
- a limit stands in its own column (Min, Typ or Max) with its unit, an empty one is empty, an owed one says tbd;
- a pin has the colour of its kind (`pw-pin-KIND`);
- a quantity, a text, every note and every condition of the fact is in its row, and a value from simulation says sim.
"""

import html.parser


class Rows(html.parser.HTMLParser):
    """The groups of a page, and the cells of each row that names its fact: (data-l, text)."""

    def __init__(self):
        super().__init__()
        self.groups, self.rows, self.cells, self.cell = [], {}, None, None
        self.twice, self.classes = [], {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-group" in attrs:
            self.groups.append(attrs["data-group"])
        if tag == "tr":
            fact = attrs.get("data-fact")
            self.cells = None
            if fact:
                if fact in self.rows:
                    self.twice.append(fact)
                self.cells = self.rows[fact] = []
                self.fact, self.classes[fact] = fact, set()
        elif tag in ("td", "th") and self.cells is not None:
            self.cell = [attrs.get("data-l", ""), ""]
            self.cells.append(self.cell)
            self.classes[self.fact].update(attrs.get("class", "").split())

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[1] += data


def norm(text):
    return " ".join(text.split())


def number(text):
    """A number or quantity as the page prints it: a real minus sign, "to" in a range."""
    return norm(text.replace("-", "−").replace("..", " to "))


def said(text):
    """A text without its formatting, as the page prints it: only the numbers it inserts are changed."""
    out = ""
    for s in text["spans"]:
        if s["kind"] == "subscript":
            out += s["base"] + s["sub"]
        elif s["kind"] == "reference":
            numeric = s["field"] in ("min", "typ", "max", "value")
            out += "tbd" if s["state"] == "tbd" else number(s["text"]) if numeric else said(s)
        else:
            out += s["text"]
    return norm(out)


def fact_problems(fact, cells):
    bad = []
    texts = [norm(t) for _, t in cells]
    row = " | ".join(texts)
    if texts[0] != norm(fact["label"]):
        bad.append(f"is called {texts[0]!r}, the fact {fact['label']!r}")
    if fact["form"] == "limits":
        columns = {name: norm(t) for name, t in cells if name}
        for side in ("min", "typ", "max"):
            limit = fact[side]
            want = "" if limit is None else "tbd" if limit["state"] == "tbd" else number(limit["decimal"])
            got = columns.get(side.capitalize())
            if got != want:
                bad.append(f"{side} is {got!r}, the fact says {want!r}")
        if (fact["unit"] or "") not in texts:
            bad.append(f"has no unit {fact['unit']}")
    else:
        stated = fact[fact["form"]]
        if stated["state"] == "tbd":
            want = "tbd"
        else:
            want = said(stated) if fact["form"] == "text" else number(stated["text"])
        # the unit of a quantity has its own column
        if want not in texts and want not in [f"{a} {b}" for a, b in zip(texts, texts[1:])]:
            bad.append(f"does not say {want!r}: {row}")
    conditions = fact["conditions"]["inherited"] + fact["conditions"]["own"]
    for want in [said(n) for n in fact["notes"]] + [number(c["text"].replace(" in ", " ").replace("_", "")) for c in conditions]:
        if want not in texts[-1]:
            bad.append(f"its notes do not say {want!r}")
    status = fact["status"]["own"] or fact["status"]["inherited"]
    word = {"simulated": "sim", "calculated": "calculated", "estimate": "estimate"}.get(status)
    if word and fact["form"] != "text" and word not in texts[-1].split("; "):
        bad.append(f"does not say that it is {status}")
    if fact["unsettled"] and not texts[-1].endswith("tbd"):
        bad.append("does not say that it is not decided (tbd)")
    return bad


def row_problems(table, row, cells, classes):
    texts = [norm(t) for _, t in cells]
    shown = [(c, cell) for c, cell in zip(table["columns"], row["cells"]) if c["name"] != "kind"]
    if len(texts) != len(shown):
        return [f"has {len(texts)} cells, the table {len(shown)}"]
    bad = []
    for column, cell in zip(table["columns"], row["cells"]):
        if column["name"] == "kind" and f"pw-pin-{cell['word']}" not in classes:
            bad.append(f"has not the colour of its kind, {cell['word']}")
    for (column, cell), got in zip(shown, texts):
        if cell is None:
            ok, want = got in ("", "—"), ""
        else:
            if cell["state"] == "tbd":
                want = norm(f"tbd {cell['unit'] or ''}")
            elif cell["type"] == "text":
                want = said(cell)
            elif cell["type"] == "integer":
                want = str(cell["value"])
            else:
                want = cell["word"] if cell["type"] == "one-of" else number(cell["text"])
            ok = got == want
        if not ok:
            bad.append(f"{column['heading']} is {got!r}, the fact says {want!r}")
    return bad


def problems(page, facts, not_shown):
    """What the page's HTML misses or says otherwise than the facts, one line each."""
    p = Rows()
    p.feed(page)
    bad = [f"{i} has two rows" for i in p.twice]
    items = {i["id"]: i for i in facts["items"]}
    known = set()
    for name in not_shown:
        if name not in items:
            bad.append(f"not_shown names {name}, which the facts do not have")
    for name, item in items.items():
        if name in not_shown:
            if name in p.groups:
                bad.append(f"{name} is on the page and in not_shown")
            continue
        if p.groups.count(name) != 1:
            bad.append(f"{name} ({item['label']}) is on the page {p.groups.count(name)} times: put it into a tab, or "
                       "into not_shown of data/portwright.toml")
            continue
        for part in item["facts"] if item["kind"] == "group" else item["rows"]:
            known.add(part["id"])
            cells = p.rows.get(part["id"])
            if not cells:
                bad.append(f"{part['id']} has no row")
            elif item["kind"] == "group":
                bad += [f"{part['id']}: {b}" for b in fact_problems(part, cells)]
            else:
                bad += [f"{part['id']}: {b}" for b in row_problems(item, part, cells, p.classes[part["id"]])]
    bad += [f"{i} is on the page but not in the facts" for i in p.rows if i not in known]
    return bad
