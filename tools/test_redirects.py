"""Tests of tools/redirects.py: the short links' names, addresses, clashes and pages.

Usage: python3 tools/test_redirects.py (in `just test`)
"""

import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import check_live  # noqa: E402
import redirects  # noqa: E402


class Links(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.build = pathlib.Path(self.tmp.name)
        (self.build / "can").mkdir()
        (self.build / "can/index.html").write_text("<p>the CAN line</p>")

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, name, url, rules=()):
        return redirects.problems({name: url}, self.build, rules)

    def test_a_good_link_is_written_and_may_be_written_again(self):
        table = {"berc": "https://berc.vhrd.tech/", "docs/can": "https://example.com/a?b=1&c=2"}
        for _ in range(2):
            self.assertEqual(redirects.problems(table, self.build), [])
            redirects.write(table, self.build)
        html = (self.build / "docs/can/index.html").read_text()
        self.assertIn('content="0; url=https://example.com/a?b=1&amp;c=2"', html)

    def test_names_and_addresses_that_are_refused(self):
        for name in ("Berc", "../up", "/berc", "berc/", "a b", ""):
            self.assertTrue(self.problems(name, "https://example.com/"), name)
        for url in ("http://example.com/", "//example.com", "javascript:alert(1)", "https://", "https://a b/", 5,
                    "https://vhrd.tech/can/"):
            self.assertTrue(self.problems("x", url), url)

    def test_a_page_or_an_old_path_is_never_hidden(self):
        self.assertTrue(self.problems("can", "https://example.com/"))
        self.assertTrue(self.problems("blog", "https://example.com/", [re.compile("^/blog(/|$)")]))
        self.assertEqual((self.build / "can/index.html").read_text(), "<p>the CAN line</p>")

    def test_the_live_check_misses_a_link_that_was_not_written(self):
        self.assertTrue(check_live.short_links(self.build))
        redirects.write(redirects.links(), self.build)
        self.assertEqual(check_live.short_links(self.build), [])


if __name__ == "__main__":
    unittest.main()
