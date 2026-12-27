"""The connector: what it returns, and that it keeps to Chronicle's interface.

The files are made up. The last test needs a copy of the Chronicle repository, named in
CHRONICLE_REPO, and is skipped without one.
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import taste_connector  # noqa: E402

ITEMS = [
    {"item_id": "i1", "venue_name": "Oolong House", "domain": "restaurant", "category": "tea_room", "cuisine": ["tea", "cake"], "rating": 4.5,
     "address": "2 Leaf Street, Fakeville", "visit_dates": ["2031-01-01"], "updated_at": "2031-01-09T00:00:00Z", "google_maps_url": "https://maps.example.com/1"},
    {"item_id": "i2", "name": "Example Inn", "domain": "hotel", "city": "Exampleton", "summary": {"odd": 1}},
    {"item_id": "i3", "domain": "restaurant"},
]
SIGNALS = [
    {"signal_id": "s1", "item_id": "i1", "venue_name": "Oolong House", "domain": "restaurant", "event_date": "2031-02-03T10:00:00", "amount": 18.5, "created_at": "2031-02-04"},
    {"signal_id": "s2", "venue_name": "OOLONG HOUSE", "domain": "restaurant", "date": "2031-01-01", "amount": 9.0, "created_at": "2031-01-02"},
    {"signal_id": "s3", "venue_name": "Robin's Noodles", "domain": "restaurant", "event_date": "2031-03-01", "created_at": "2031-03-01"},
]


class TestTasteConnector(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = tmp.name
        for name, rows in (("items.jsonl", ITEMS), ("signals.jsonl", SIGNALS)):
            with open(os.path.join(self.data, name), "w", encoding="utf-8") as f:
                f.write("\n".join(map(json.dumps, rows)) + '\n"just text"\n{"cut off')
        self.taste = taste_connector.connector({"data": self.data})

    def test_a_place_with_its_visits(self):
        r = self.taste.get("i1")
        self.assertEqual((r["title"], r["when"], r["updated"], r["link"]), ("Oolong House", "2031-02-03", "2031-02-04", "https://maps.example.com/1"))
        self.assertEqual(r["text"], "2 times, last on 2031-02-03\nkind: restaurant, tea room, tea, cake\naddress: 2 Leaf Street, Fakeville\n"
                                    "rating: 4.5\ndates: 2031-02-03 (18.50), 2031-01-01 (9.00)")

    def test_a_visit_without_an_item_is_a_place_too(self):
        self.assertEqual([r["title"] for r in self.taste.search("noodles")], ["Robin's Noodles"])
        self.assertEqual(self.taste.health(), {"ok": True, "records": 3, "as_of": "2031-03-01"})

    def test_search(self):
        self.assertEqual([r["id"] for r in self.taste.search("tea in fakeville")], ["i1"])
        self.assertEqual((self.taste.search("?!"), self.taste.search("tea", type="letter")), ([], []))

    def test_a_kind_left_out_is_nowhere(self):
        t = taste_connector.connector({"data": self.data, "skip_domains": ["Hotel"]})
        self.assertEqual((t.get("i2"), t.search("example inn")), (None, []))

    def test_from_a_shell(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(taste_connector.main(["search", '{"query": "inn"}', "--options", json.dumps({"data": self.data})]), 0)
        self.assertEqual(json.loads(out.getvalue())[0]["title"], "Example Inn")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(taste_connector.main(["health", "--options", '{"data": "/nowhere"}']), 1)

    def test_it_conforms(self):
        repo = os.environ.get("CHRONICLE_REPO", "")
        if not os.path.isfile(os.path.join(repo, "engine", "conformance.py")):
            self.skipTest("set CHRONICLE_REPO to a copy of the Chronicle repository to run this")
        sys.path.insert(0, repo)
        self.addCleanup(sys.path.remove, repo)
        from engine.conformance import check
        self.assertEqual(check(taste_connector.connector, {"data": self.data}), [])


if __name__ == "__main__":
    unittest.main()
