#!/usr/bin/env python3
"""Taste as a connector: read places and purchases from any agent, with or without Chronicle.

One record per place or thing the user went to, ordered from or bought, with what it is and
when. It only reads Taste's files. Standard library only.

From a shell (or any agent that can run a command):

    python3 scripts/taste_connector.py search '{"query": "noodles"}' --options '{"data": "/path/to/ocas-taste"}'

From Chronicle, name this file as a connector. The methods are its connector interface,
version 1: https://github.com/indigokarasu/chronicle-agent-context-and-memory/blob/main/docs/connectors.md

Options:
    data            the folder with signals.jsonl and items.jsonl; default $TASTE_DATA_DIR, else
                    commons/data/ocas-taste under $HERMES_HOME (~/.hermes)
    skip_domains    kinds of things to leave out of everything, such as ["hotel"]
"""
import argparse
import json
import math
import os
import re
import sys
from pathlib import Path


def default_data():
    home = Path(os.environ.get("HERMES_HOME") or "~/.hermes").expanduser()
    return os.environ.get("TASTE_DATA_DIR") or str(home / "commons" / "data" / "ocas-taste")


def norm(name) -> str:
    return " ".join(re.findall(r"\w+", re.sub(r"['\u2019]", "", str(name or "").lower())))


def day(value) -> str:
    m = re.match(r"\d{4}-\d{2}-\d{2}", str(value or ""))
    return m.group(0) if m else ""


def plain(value) -> str:
    """A field as text: the files hold strings, numbers and lists side by side."""
    if isinstance(value, (list, tuple)):
        return ", ".join(filter(None, map(plain, value)))
    return " ".join(str(value).replace("_", " ").split()) if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


class Taste:
    def __init__(self, options):
        self.data = Path(options.get("data") or default_data()).expanduser()
        self.skip = {str(d).lower() for d in options.get("skip_domains") or []}

    def _lines(self, name) -> list:
        """Every object in a file. A line that is broken, or half written, is passed over."""
        out = []
        with open(self.data / name, encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict) and str(d.get("domain") or "").lower() not in self.skip:
                    out.append(d)
        return out

    def _all(self) -> list:
        items, names, visits = {}, {}, {}
        for d in self._lines("items.jsonl") if (self.data / "items.jsonl").exists() else []:
            title = plain(d.get("venue_name")) or plain(d.get("name"))
            if d.get("item_id") and title:
                items[str(d["item_id"])] = d
                names.setdefault(norm(title), str(d["item_id"]))
        for s in self._lines("signals.jsonl"):
            title = plain(s.get("venue_name")) or plain(s.get("name")) or plain(s.get("merchant_name"))
            key = str(s.get("item_id") or "")
            if key not in items:
                key = names.get(norm(title)) or "name:" + norm(title)
            if key != "name:":
                items.setdefault(key, {"venue_name": title, "domain": s.get("domain")})
                visits.setdefault(key, []).append(s)
        return [self._record(k, items[k], visits.get(k, [])) for k in sorted(items)]

    @staticmethod
    def _record(key, d, signals) -> dict:
        when = {}
        for s in signals:
            at = day(s.get("event_date")) or day(s.get("date"))
            if at:
                when.setdefault(at, s.get("amount"))
        for v in d.get("visit_dates") if isinstance(d.get("visit_dates"), list) else []:
            if day(v):
                when.setdefault(day(v), None)
        days = sorted(when, reverse=True)
        lines = []
        if days:
            lines.append("%d time%s, last on %s" % (len(days), "" if len(days) == 1 else "s", days[0]))
        address = plain(d.get("address")) or plain(d.get("formatted_address")) or ", ".join(filter(None, (plain(d.get("city")), plain(d.get("state")))))
        for k, v in (("kind", ", ".join(dict.fromkeys(filter(None, (plain(d.get(x)) for x in ("domain", "category", "cuisine")))))),
                     ("address", address), ("rating", plain(d.get("rating"))),
                     ("about", plain(d.get("summary"))),
                     ("dates", ", ".join(x + (" (%.2f)" % when[x] if isinstance(when[x], (int, float)) else "") for x in days[:40]))):
            if v:
                lines.append("%s: %s" % (k, v))
        out = {"id": key, "type": "place", "title": plain(d.get("venue_name")) or plain(d.get("name")),
               "text": "\n".join(lines) or "no date known"}
        if days:
            out["when"] = days[0]
        changed = max([day(d.get(k)) for k in ("updated_at", "enriched_at", "created_at")] + [day(s.get("created_at")) for s in signals])
        if changed:
            out["updated"] = changed
        link = str(d.get("google_maps_url") or "")
        if link.startswith("https://"):
            out["link"] = link
        return out

    def describe(self):
        return {"interface": 1, "name": "taste", "version": "1.0", "title": "Places and purchases",
                "about": "Restaurants, stays, shops and other things the user went to, ordered or bought, and when.",
                "record_types": ["place"], "supports": ["describe", "health", "get", "search", "changes"]}

    def health(self):
        rows = self._all()
        return {"ok": True, "records": len(rows), "as_of": max((r.get("updated") or r.get("when") or "" for r in rows), default="")}

    def get(self, id):
        return next((r for r in self._all() if r["id"] == str(id)), None)

    def search(self, query, limit=20, type=None):
        """Records with the words of the query, rare words counting more, then the latest first."""
        if type not in (None, "", "place"):
            return []
        words = list(dict.fromkeys(norm(query).split()))
        words = [w for w in words if len(w) > 2] or words
        rows = self._all()
        hay = [(" " + norm(r["title"]), " " + norm(r["text"])) for r in rows]      # a word counts from its start
        words = [" " + w for w in words]
        worth = {w: math.log(1 + len(rows) / (1 + sum(w in t or w in b for t, b in hay))) for w in words}
        scored = [(sum(worth[w] * (3 * (w in t) + (w in b)) for w in words), r) for (t, b), r in zip(hay, rows)]
        hits = sorted((x for x in scored if x[0]), key=lambda x: (x[0], x[1].get("when", ""), x[1]["id"]), reverse=True)
        return [r for _s, r in hits[:int(limit)]]

    def changes(self, since=None, limit=100):
        """The full list, by id: Taste merges doubles, and the one that goes leaves no trace."""
        rows = [r for r in self._all() if not since or r["id"] > since]
        page, more = rows[:int(limit)], len(rows) > int(limit)
        return {"records": page, "next": page[-1]["id"] if more else None, "more": more, "full": True}


def connector(options):
    return Taste(options)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read places and purchases as JSON. It never changes one.")
    ap.add_argument("method", choices=["describe", "health", "get", "search", "changes"])
    ap.add_argument("arguments", nargs="?", default="{}", help='a JSON object, such as {"query": "..."} or {"id": "..."}')
    ap.add_argument("--options", default=os.environ.get("TASTE_CONNECTOR_OPTIONS", "{}"),
                    help='a JSON object, such as {"data": "/path/to/ocas-taste"}; default $TASTE_CONNECTOR_OPTIONS')
    a = ap.parse_args(argv)
    try:
        out = getattr(connector(json.loads(a.options)), a.method)(**json.loads(a.arguments))
    except (OSError, ValueError, TypeError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
