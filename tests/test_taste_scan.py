#!/usr/bin/env python3
"""taste_scan.py and email_scan.py: token expiry formats, settings from config.json, and
read-only access. Everything here is made up, and nothing goes over the network.
"""
import importlib.util
import json
import os
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def _load(name, **env):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / ("%s.py" % name))
    mod = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, env), redirect_stdout(StringIO()):
        spec.loader.exec_module(mod)
    return mod


ts = _load("taste_scan")


class TasteScanTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)

    def skill(self, **config):
        (self.data / "config.json").write_text(json.dumps(config))
        return ts.TasteSkill(str(self.data))

    def test_every_expiry_format_is_read(self):
        want = "2031-01-01T00:00:00"
        for value in ("2031-01-01T00:00:00", "2031-01-01T00:00:00Z", "2031-01-01T00:00:00+00:00", "2030-12-31T16:00:00-08:00",
                      "2031-01-01T00:00:00.123456", "2031-01-01T00:00:00.123456Z", 1924992000, 1924992000.5, "1924992000"):
            self.assertEqual(ts.plain_expiry(value), want, value)
        for value in (None, "", "soon", True):
            self.assertIsNone(ts.plain_expiry(value), value)

    def test_a_token_file_is_read_with_the_least_access_and_not_changed(self):
        asked = []
        creds = types.SimpleNamespace(from_authorized_user_info=lambda info, scopes: asked.append((info["expiry"], scopes)))
        token = self.data / "operator_email.json"
        wide = ts.READ_ONLY_SCOPES + ["https://www.googleapis.com/auth/calendar"]
        token.write_text(json.dumps({"expiry": 1924992000, "scopes": wide}))
        before = token.read_bytes()
        with mock.patch.object(ts, "Credentials", creds, create=True):
            ts.TasteSkill._load_credentials(token)
        self.assertEqual(asked, [("2031-01-01T00:00:00", ts.READ_ONLY_SCOPES)])
        self.assertEqual(token.read_bytes(), before)

    def test_city_suffixes_come_from_the_settings(self):
        self.assertEqual(self.skill()._normalize_calendar_venue("Reservation at Cafe X - Fakeville"), "Cafe X - Fakeville")
        self.assertEqual(self.skill(strip_cities=["Fakeville"])._normalize_calendar_venue("Reservation at Cafe X - Fakeville"), "Cafe X")

    def test_events_to_skip_come_from_the_settings(self):
        event = ("Dinner at Example Gym", "2 Leaf Street", "")
        self.assertTrue(self.skill()._is_venue_event(*event))
        self.assertFalse(self.skill(exclude_event_keywords=["Example Gym"])._is_venue_event(*event))

    def test_the_outside_classifier_is_off_by_default(self):
        with mock.patch.object(ts, "_classify_email_type_jev", return_value="other") as jev:
            self.assertEqual(self.skill()._classify_email_type("Hello", "text"), "unknown")
            jev.assert_not_called()
            self.assertEqual(self.skill(email_scan={"use_jev": True})._classify_email_type("Hello", "text"), "other")


class Calendar:
    """Just enough of the Calendar API: one calendar with three events."""
    def calendarList(self):
        return self

    events = calendarList

    def list(self, **kwargs):
        rows = [{"id": "c1", "accessRole": "owner"}] if not kwargs else [
            {"id": str(i), "summary": s, "start": {"date": "2031-01-0%d" % i}}
            for i, s in enumerate(("Dinner at Cafe X - Fakeville", "Lunch at Oolong House", "Call with Pat"), 1)]
        return types.SimpleNamespace(execute=lambda: {"items": rows})


class EmailScanTest(unittest.TestCase):
    def test_every_event_is_looked_at_and_saved(self):
        with tempfile.TemporaryDirectory() as data, redirect_stdout(StringIO()):
            Path(data, "config.json").write_text(json.dumps({"strip_cities": ["Fakeville"]}))
            es = _load("email_scan", TASTE_DATA_DIR=data)
            scopes = []
            es._google_auth = lambda: lambda api, version, scope, account: scopes.extend(scope) or Calendar()
            es.main()
            saved = [json.loads(line) for line in Path(data, "extractions.jsonl").read_text().splitlines()]
            self.assertEqual([e["venue_name"] for e in saved], ["Cafe X", "Oolong House"])
            self.assertEqual(len(Path(data, "signals.jsonl").read_text().splitlines()), 2)
            self.assertTrue(all(s.endswith(".readonly") for s in scopes) and scopes)


if __name__ == "__main__":
    unittest.main()
