"""Tests of tools/page_facts.py on a small export and page: the right page passes, each kind of difference is named.

Usage: python3 tools/test_page_facts.py (in `just test`)
"""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import page_facts  # noqa: E402


def text(words):
    return {"text": words, "spans": [{"kind": "text", "text": words}]}


def limit(decimal):
    return {"state": "given", "decimal": decimal, "unit": "A", "conditions": []}


FACT = {"id": "vbus.back", "label": "Current, device to computer", "form": "limits", "unit": "A", "unsettled": False,
        "min": limit("-5.45"), "typ": None, "max": {"state": "tbd", "unit": "A"}, "value": None, "text": None,
        "status": {"own": "simulated", "inherited": None}, "conditions": {"own": [], "inherited": []},
        "notes": [text("hardware limit, latch-off")]}
QUANTITY = {**FACT, "id": "vbus.esd", "label": "ESD", "form": "value", "unit": "kV", "min": None, "max": None,
            "value": {"state": "given", "text": "±8 kV"}, "status": {"own": None, "inherited": "target"}, "notes": []}
FACTS = {"items": [
    {"kind": "group", "id": "vbus", "label": "VBUS switch", "facts": [FACT, QUANTITY]},
    {"kind": "table", "id": "j1", "label": "J1", "columns": [{"name": "pin", "heading": "Pin"},
                                                              {"name": "kind", "heading": "kind"}],
     "rows": [{"id": "j1.a", "cells": [{"state": "given", "type": "integer", "value": 1},
                                        {"state": "given", "type": "one-of", "word": "io"}]}]},
    {"kind": "group", "id": "perf", "label": "Performance", "facts": []},
]}
PAGE = """<div data-group="vbus"><table>
<tr data-fact="vbus.back"><th>Current, device to computer</th><td data-l="Min">−5.45</td><td data-l="Typ"></td>
<td data-l="Max"><span>tbd</span></td><td>A</td><td>hardware limit, latch-off; <em>sim</em></td></tr>
<tr data-fact="vbus.esd"><th>ESD</th><td colspan="3">±8</td><td>kV</td><td></td></tr></table></div>
<div data-group="j1"><table><tr data-fact="j1.a"><td class="pw-pin pw-pin-io">1</td></tr></table></div>"""


class Facts(unittest.TestCase):
    def check(self, page=PAGE, not_shown=("perf",)):
        return page_facts.problems(page, FACTS, not_shown)

    def differs(self, old, new, names):
        self.assertIn(old, PAGE)
        self.assertTrue(any(names in p for p in self.check(PAGE.replace(old, new))), self.check(PAGE.replace(old, new)))

    def test_the_right_page_passes(self):
        self.assertEqual(self.check(), [])

    def test_a_group_that_is_neither_shown_nor_listed(self):
        self.assertIn("perf (Performance) is on the page 0 times", self.check(not_shown=())[0])

    def test_a_listed_group_that_the_facts_do_not_have(self):
        self.assertIn("not_shown names old", self.check(not_shown=("perf", "old"))[0])

    def test_a_wrong_number(self):
        self.differs("−5.45", "−5", "vbus.back: min is '−5'")

    def test_a_number_in_the_wrong_column(self):
        self.differs('<td data-l="Min">−5.45</td><td data-l="Typ"></td>', '<td data-l="Min"></td><td data-l="Typ">−5.45</td>',
                     "vbus.back: typ is '−5.45'")

    def test_the_other_direction(self):
        self.differs("device to computer", "computer to device", "is called")

    def test_a_lost_note_and_status(self):
        self.differs("hardware limit, latch-off; ", "", "notes do not say")
        self.differs("; <em>sim</em>", "", "simulated")

    def test_a_wrong_unit(self):
        self.differs("<td>A</td>", "<td>mA</td>", "no unit A")
        self.differs("<td>kV</td>", "<td>V</td>", "does not say '±8 kV'")

    def test_a_pin_without_its_colour(self):
        self.differs(" pw-pin-io", "", "j1.a: has not the colour of its kind, io")

    def test_a_missing_row_and_an_unknown_one(self):
        self.differs('data-fact="j1.a"', 'data-fact="j1.b"', "j1.a has no row")
        self.differs('data-fact="j1.a"', 'data-fact="j1.b"', "j1.b is on the page but not in the facts")


if __name__ == "__main__":
    unittest.main()
