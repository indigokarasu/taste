"""The connector: what it returns, and that it keeps to Chronicle's interface.

The files are made up. The last tests need a copy of the Chronicle repository, named in
CHRONICLE_REPO, and are skipped without one.
"""
import io
import json
import os
import re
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
PREFERENCES = [
    {"id": "p1", "area": "travel", "topic": "seats", "statement": "Sits facing backwards on trains.", "basis": "said", "source": "a chat", "date": "2031-02"},
    {"area": "books", "topic": "novels", "statement": "Gives up on novels without chapters.", "signal": "avoids", "basis": "noted", "date": "2031-04-05"},
]
BRANDS = [
    {"brand": "Pretend Ferries", "kind": "ferry line", "signal": "avoids", "evidence": "Two missed crossings.", "basis": "said", "source": "a chat", "last": "2031-03-02"},
    {"brand": "Mockwell Socks", "kind": "clothes", "signal": "buys often", "dates": ["2030-05-01", "2031-01-02", "2030-11-11", "2031-01-02"]},
    {"brand": "Sample Birdbaths", "kind": "home", "date": "2031-01-20"},
]
PURCHASES = [
    {"item": "Striped socks", "brand": "Mockwell Socks", "kind": "clothes", "dates": ["2030-05-01", "2031-01-02"], "kept": True},
    {"id": "b_2", "item": "Stone birdbath", "brand": "Sample Birdbaths", "kind": "home", "date": "2031-01-20", "kept": False, "note": "May be a gift."},
]
VISITS = [
    {"id": "v1", "place": "Fakeville Museum of Kites", "kind": "museum", "city": "Fakeville", "address": "9 String Lane, Fakeville",
     "dates": ["2030-07-04", "2031-05-06", "2031-01-01"], "basis": "worked_out", "source": "the calendar"},
    {"id": "v2", "place": "Example Inn", "kind": "overnight", "city": "Exampleton", "first": "2031-04-01", "last": "2031-04-03"},
    {"id": "v3", "place": "Placeholder Lodge", "kind": "hotel stay", "city": "Nowhere Bay", "first": "2031-06-01", "last": "2031-06-04"},
]
MORE = {"preferences.jsonl": PREFERENCES, "brands.jsonl": BRANDS, "purchases.jsonl": PURCHASES, "visits.jsonl": VISITS}
EVERYTHING = {"items.jsonl": ITEMS, "signals.jsonl": SIGNALS, **MORE}


CHRONICLE = os.environ.get("CHRONICLE_REPO", "")
CHRONICLE = CHRONICLE if os.path.isfile(os.path.join(CHRONICLE, "engine", "conformance.py")) else ""
WHY = "set CHRONICLE_REPO to a copy of the Chronicle repository to run this"


class Made(unittest.TestCase):
    def use_chronicle(self):
        sys.path.insert(0, CHRONICLE)
        self.addCleanup(sys.path.remove, CHRONICLE)

    def made(self, files, **options):
        """A connector on a folder with these made-up files. Each has a line that is no object and one that is cut off."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, rows in files.items():
            with open(os.path.join(tmp.name, name), "w", encoding="utf-8") as f:
                f.write("\n".join(map(json.dumps, rows)) + '\n"just text"\n\n{"cut off')
        return taste_connector.connector({"data": tmp.name, **options})

    def one(self, item, signals=(), **options):
        """The record of one made-up place."""
        return self.made({"items.jsonl": [{"item_id": "x", "venue_name": "Oolong House", "domain": "restaurant", **item}], "signals.jsonl": list(signals)}, **options).get("x")


class TestTasteConnector(Made):
    def setUp(self):
        self.taste = self.made({"items.jsonl": ITEMS, "signals.jsonl": SIGNALS})
        self.data = str(self.taste.data)

    def test_a_place_with_its_visits(self):
        r = self.taste.get("i1")
        self.assertEqual((r["title"], r["when"], r["updated"], r["link"]), ("Oolong House", "2031-02-03", "2031-02-04", "https://maps.example.com/1"))
        self.assertEqual(r["text"], "2 times, last on Monday 2031-02-03, first on Wednesday 2031-01-01\nkind: restaurant, tea room, tea, cake\n"
                                    "address: 2 Leaf Street, Fakeville\nrating: 4.5\ndates: Monday 2031-02-03 (18.50), Wednesday 2031-01-01 (9.00)")

    def test_a_visit_without_an_item_is_a_place_too(self):
        self.assertEqual([r["title"] for r in self.taste.search("noodles")], ["Robin's Noodles"])
        self.assertEqual(self.taste.health(), {"ok": True, "records": 3, "as_of": "2031-03-01", "detail": "1 without a known day",
                                               "coverage": {"left_out": 0, "unnamed": 1, "from": "2031-02-03"}})

    def test_search(self):
        self.assertEqual([r["id"] for r in self.taste.search("tea in fakeville")], ["i1"])
        self.assertEqual((self.taste.search("?!"), self.taste.search("tea", type="letter")), ([], []))

    def test_either_file_is_enough(self):
        self.assertEqual(self.made({"items.jsonl": ITEMS}).get("i1")["when"], "2031-01-01")
        self.assertEqual([r["title"] for r in self.made({"signals.jsonl": SIGNALS}).changes()["records"]], ["Oolong House", "Robin's Noodles"])

    def test_ids_are_those_of_3_8_1(self):
        self.assertEqual([r["id"] for r in self.taste.changes()["records"]], ["i1", "i2", "name:robins noodles"])

    def test_a_file_that_changes_is_read_again(self):
        self.assertIsNone(self.taste.get("name:cafe example"))
        with open(os.path.join(self.data, "signals.jsonl"), "a", encoding="utf-8") as f:
            f.write("\n" + json.dumps({"venue_name": "Cafe Example", "date": "2031-05-05"}) + "\n")
        self.assertEqual(self.taste.get("name:cafe example")["when"], "2031-05-05")

    def test_from_a_shell(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(taste_connector.main(["search", '{"query": "inn"}', "--options", json.dumps({"data": self.data})]), 0)
        self.assertEqual(json.loads(out.getvalue())[0]["title"], "Example Inn")
        for options in ('{"data": "/nowhere"}', '{"skip_domain": ["hotel"]}'):
            with redirect_stderr(io.StringIO()):
                self.assertEqual(taste_connector.main(["health", "--options", options]), 1)


class TestVisitDays(Made):
    IMPORT, SAME_DAY = "2031-09-19T09:03:11.123456", "2031-09-19T19:30:00-07:00"

    def test_both_fields_and_the_signals_count_a_day_once(self):
        r = self.one({"visit_dates": ["2031-01-01", "2031-01-05T18:00:00Z"], "visit_days": ["2031-01-05", "2031-02-08"]}, [{"item_id": "x", "date": "2031-02-08"}])
        self.assertTrue(r["text"].startswith("3 times, last on Saturday 2031-02-08, first on Wednesday 2031-01-01"), r["text"])

    def test_an_import_time_is_no_visit_day(self):
        r = self.one({"visit_dates": ["2031-01-01", self.IMPORT]})
        self.assertEqual((r["when"], "2031-09" in r["text"]), ("2031-01-01", False))
        self.assertTrue(r["text"].startswith("at least 1 time, last on Wednesday 2031-01-01"), r["text"])
        self.assertNotIn("2031-09", self.one({}, [{"item_id": "x", "event_date": self.IMPORT}])["text"])
        self.assertEqual(self.one({}, [{"item_id": "x", "event_date": self.IMPORT, "date": "2031-08-01"}])["when"], "2031-08-01")

    def test_a_real_visit_on_the_day_of_an_import_stays(self):
        for item, signals in (({"visit_dates": [self.IMPORT, self.SAME_DAY]}, []), ({"visit_dates": [self.IMPORT, "2031-09-19"]}, []),
                              ({"visit_dates": [self.IMPORT]}, [{"item_id": "x", "event_date": self.SAME_DAY}]),
                              ({"visit_days": ["2031-09-19"]}, [{"item_id": "x", "event_date": self.IMPORT}, {"item_id": "x", "date": "2031-09-19"}]),
                              ({"visit_dates": [self.IMPORT], "visit_days": ["2031-09-19"]}, [])):
            r = self.one(item, signals)
            self.assertEqual(r["when"], "2031-09-19", (item, signals))
            self.assertTrue(r["text"].startswith("1 time, last on Friday 2031-09-19"), r["text"])

    def test_a_visit_day_that_only_an_import_made(self):
        r = self.one({"visit_days": ["2031-09-19"]}, [{"item_id": "x", "event_date": self.IMPORT}])
        self.assertNotIn("when", r)
        self.assertTrue(r["text"].startswith("at least once, on a day that isn't known"), r["text"])

    def test_a_fraction_that_another_tool_writes_is_a_real_time(self):
        self.assertEqual(self.one({"visit_dates": ["2031-09-19T19:30:00.000-07:00"]})["when"], "2031-09-19")

    def test_a_day_that_does_not_exist_is_passed_over(self):
        self.assertNotIn("when", self.one({"visit_dates": ["2031-02-30"]}))

    def test_visits_by_year(self):
        self.assertIn("\nby year: 2031 2, 2029 1\n", self.one({"visit_dates": ["2031-01-01", "2029-03-03", "2031-04-04"]})["text"])


class TestNames(Made):
    MERGED = {"aliases": ["The Old Teapot", "Oolong House"], "merged_from": ["x-old"], "city": "Fakeville"}

    def test_a_merged_place_is_found_under_both_names(self):
        t = self.made({"items.jsonl": [{"item_id": "x", "venue_name": "Oolong House", **self.MERGED}]})
        self.assertEqual([[r["id"] for r in t.search(q)] for q in ("old teapot", "oolong house")], [["x"], ["x"]])
        self.assertIn("also known as: The Old Teapot\n", t.get("x")["text"])

    def test_visits_under_the_old_name_or_id_belong_to_the_place(self):
        t = self.made({"items.jsonl": [{"item_id": "x", "venue_name": "Oolong House", **self.MERGED}],
                       "signals.jsonl": [{"venue_name": "the old teapot", "date": "2031-03-04"}, {"item_id": "x-old", "venue_name": "Teapot", "date": "2031-03-05"}]})
        self.assertEqual([(r["id"], r["when"]) for r in t.changes()["records"]], [("x", "2031-03-05")])
        self.assertIn("2 times", t.get("x")["text"])

    def test_an_old_name_that_two_places_share_or_that_is_elsewhere_stays_apart(self):
        two = [{"item_id": k, "venue_name": n, **self.MERGED} for k, n in (("x", "Oolong House"), ("y", "Pot and Leaf"))]
        for items, city in ((two, "Fakeville"), (two[:1], "Exampleton")):
            t = self.made({"items.jsonl": items, "signals.jsonl": [{"venue_name": "The Old Teapot", "city": city, "date": "2031-03-04"}]})
            self.assertIn("name:the old teapot", [r["id"] for r in t.changes()["records"]])

    def test_what_is_known_about_a_place(self):
        r = self.one({"price_level": -1, "locations": [{"city": "Fakeville"}, {"city": "Exampleton"}],
                      "metadata": {"city": "Fakeville", "cuisine": ["dumplings"], "price_level": 2, "neighborhood": "Old Harbor", "typical_items": ["jasmine tea"]}})
        for line in ("kind: restaurant, dumplings", "city: Fakeville, Exampleton", "neighborhood: Old Harbor", "price level: 2 of 4", "often ordered: jasmine tea"):
            self.assertIn(line, r["text"].split("\n"))
        self.assertIn("about: A quiet room.", self.one({"summary": {"text": "A quiet room.", "languageCode": "en"}})["text"])


class TestMoreFiles(Made):
    def text(self, name, row):
        return self.made({name: [row]}).changes()["records"][0]["text"]

    def test_each_file_alone(self):
        for name, rows in MORE.items():
            t = self.made({name: rows})
            got = t.changes()["records"]
            self.assertEqual((len(got), t.health()["records"], {r["type"] + "s.jsonl" for r in got}), (len(rows), len(rows), {name}))

    def test_a_preference(self):
        r = self.made(MORE).get("preference:p1")
        self.assertEqual(r["title"], "Travel, seats: Sits facing backwards on trains.")
        self.assertEqual(r["text"], "Sits facing backwards on trains.\nabout: travel, seats\nrests on: the user said so (a chat)\nnoted: in February 2031")
        self.assertNotIn("when", r)                          # a month is no day
        r = self.made(MORE).search("chapters")[0]
        self.assertEqual((r["when"], "rests on: noted about the user, not in their own words" in r["text"]), ("2031-04-05", True))

    def test_a_brand_says_what_it_rests_on(self):
        t = self.made(MORE)
        self.assertIn("signal: avoids\nkind: ferry line\nevidence: Two missed crossings.\nrests on: the user said so (a chat)", t.search("pretend ferries")[0]["text"])
        socks = t.search("mockwell", type="brand")[0]
        self.assertIn("rests on: bought 3 times, the user didn't say it\ndates: 3 days, last on Thursday 2031-01-02, first on Wednesday 2030-05-01", socks["text"])
        self.assertIn("rests on: a guess from one order", t.search("sample birdbaths", type="brand")[0]["text"])
        self.assertIn("rests on: not noted where this comes from", self.text("brands.jsonl", {"brand": "Pretend Ferries"}))
        self.assertIn("rests on: bought more than once, the user", self.text("brands.jsonl", {"brand": "Pretend Ferries", "first": "2031-01-01", "last": "2031-02-02"}))

    def test_a_purchase(self):
        r = self.made(MORE).get("purchase:b_2")
        self.assertEqual(r["text"], "bought on Monday 2031-01-20\nbrand: Sample Birdbaths\nkind: home\nkept: sent back\nnote: May be a gift.\n"
                                    "rests on: an order; it doesn't show that the user likes it")

        self.assertTrue(self.text("purchases.jsonl", {"item": "Kite string", "first": "2031-01-01", "last": "2031-02-02"}).startswith("bought more than once, last on Sunday 2031-02-02"))

    def test_a_visit(self):
        t = self.made(MORE)
        self.assertEqual(t.get("visit:v1")["text"], "3 days, last on Tuesday 2031-05-06, first on Thursday 2030-07-04\nkind: museum\naddress: 9 String Lane, Fakeville\n"
                                                    "rests on: worked out, the user didn't say it (the calendar)\ndates: Tuesday 2031-05-06, Wednesday 2031-01-01, Thursday 2030-07-04")
        self.assertTrue(t.get("visit:v2")["text"].startswith("from Tuesday 2031-04-01 to Thursday 2031-04-03\nkind: overnight\ncity: Exampleton"))
        self.assertTrue(self.text("visits.jsonl", {"place": "Fakeville", "first": "2031-04-01"}).startswith("from Tuesday 2031-04-01 on"))
        self.assertTrue(self.text("visits.jsonl", {"place": "Fakeville", "first": "2030-04-01", "last": "2031-04-01", "days": 7}).startswith("7 days, last on"))
        self.assertTrue(self.text("visits.jsonl", {"place": "Fakeville", "first": "2031-04-01", "last": "2031-04-08", "days": 7}).startswith("from Tuesday"))

    def test_a_later_line_with_the_same_id_counts(self):
        t = self.made({"brands.jsonl": [*BRANDS, {**BRANDS[0], "signal": "fine again"}]})
        self.assertEqual(len(t.changes()["records"]), 3)
        self.assertIn("signal: fine again", t.search("pretend ferries")[0]["text"])

    def test_two_visits_to_one_place_without_an_id_are_two(self):
        rows = [{"place": "Fakeville", "date": "2031-04-01"}, {"place": "Fakeville", "date": "2031-05-01"}, {"kind": "museum"}]
        t = self.made({"visits.jsonl": rows})
        self.assertEqual((len(t.changes()["records"]), t.health()["coverage"]["unnamed"]), (2, 1))


class TestOptions(Made):
    def everything(self, t):
        return json.dumps([t.changes(None, 100), t.search("example inn hotel lodge exampleton nowhere"), t.health(), t.get("i2"), t.get("visit:v2"), t.get("visit:v3")])

    def test_a_kind_left_out_is_nowhere(self):
        t = self.made(EVERYTHING, skip_domains=["Hotel"])
        self.assertFalse(re.search("Example Inn|Lodge|Exampleton", self.everything(t)))
        self.assertEqual((len(t.changes()["records"]), t.health()["coverage"]["left_out"]), (10, 3))
        t = self.made(EVERYTHING, skip_domains=["clothes", "books", "seat"])
        self.assertFalse(re.search("ocks|chapters|backwards", self.everything(t)))

    def test_a_visit_filed_under_another_kind_does_not_bring_it_back(self):
        t = self.made({"items.jsonl": ITEMS, "signals.jsonl": [{"item_id": "i2", "venue_name": "Example Inn", "domain": "travel", "date": "2031-01-01"}]}, skip_domains=["hotel"])
        self.assertEqual([r["id"] for r in t.changes()["records"]], ["i1"])

    def test_only_some_types(self):
        t = self.made(EVERYTHING, types=["visit", "preference"])
        self.assertEqual(t.describe()["record_types"], ["preference", "visit"])
        self.assertEqual({r["type"] for r in t.changes()["records"]}, {"preference", "visit"})
        self.assertEqual((t.get("i1"), t.search("oolong"), t.search("socks", type="brand")), (None, [], []))
        self.assertNotIn("Example Inn", self.everything(self.made(EVERYTHING, types=["visit"], skip_domains=["hotel"])))

    def test_what_it_does_not_know_is_refused(self):
        for wrong in ({"skip_domain": ["hotel"]}, {"skip_domains": "hotel"}, {"types": ["visits"]}, {"types": "visit"}):
            with self.assertRaises(ValueError):
                taste_connector.connector(wrong)


# Made-up questions, and the record that must come first.
QUESTIONS = [
    ("when was I last at Robin's Noodles", "name:robins noodles"),
    ("which ferry line do I avoid", "Pretend Ferries"),
    ("have I been to the kite museum in Fakeville", "visit:v1"),
    ("how do I like to sit on trains", "preference:p1"),
    ("what birdbath did I send back", "purchase:b_2"),
    ("tea in Fakeville", "i1"),
]


class TestWithChronicle(Made):
    @unittest.skipUnless(CHRONICLE, WHY)
    def test_it_conforms(self):
        self.use_chronicle()
        from engine import conformance
        for files in (EVERYTHING, {"items.jsonl": ITEMS}, {"visits.jsonl": VISITS}):
            options = {"data": str(self.made(files).data)}
            self.assertEqual(conformance.check(taste_connector.connector, options), [])
            if hasattr(conformance, "advice"):               # Chronicle has it from the version after 5.17.0
                self.assertEqual(conformance.advice(taste_connector.connector, options), [])


class TestQuestions(Made):
    def test_the_right_record_comes_first(self):
        t = self.made(EVERYTHING)
        for question, first in QUESTIONS:
            r = t.search(question)[0]
            self.assertIn(first, (r["id"], r["title"]), question)

    @unittest.skipUnless(CHRONICLE, WHY)
    def test_through_the_memory_server(self):
        """From the files to an answer, by words: the model here is a stand-in that knows no meanings."""
        self.use_chronicle()
        from chronicle_server.memory import Memory
        from chronicle_server.settings import Settings
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        with open(os.path.join(home.name, "config.json"), "w", encoding="utf-8") as f:
            json.dump({"engine": {"embeddings": {"model": "hashing"}}, "sources": [
                {"name": "taste", "connector": taste_connector.__file__, "options": {"data": str(self.made(EVERYTHING).data)}}]}, f)
        memory = Memory(Settings.load(home.name))
        self.addCleanup(memory.close)
        report = memory.refresh()
        self.assertEqual((report["problems"], report["sources"]["taste"]["records"]), ([], 13))
        for question, first in QUESTIONS:
            r = memory.recall.search(question, 5, ["taste"], [])["results"][0]
            self.assertIn(first, (r["id"], r["title"]), question)


if __name__ == "__main__":
    unittest.main()
