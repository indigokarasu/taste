#!/usr/bin/env python3
"""Taste as a connector: read places, purchases and preferences from any agent, with or without Chronicle.

One record per place or thing the user went to, ordered from or bought, with what it is and
when. Four more files, if they are there, add preferences, brands, purchases and visits. It only
reads Taste's files. Standard library only.

From a shell (or any agent that can run a command):

    python3 scripts/taste_connector.py search '{"query": "noodles"}' --options '{"data": "/path/to/ocas-taste"}'

From Chronicle, name this file as a connector. The methods are its connector interface,
version 1: https://github.com/indigokarasu/chronicle-agent-context-and-memory/blob/main/docs/connectors.md

Options (one that isn't listed here is refused):
    data            the folder with Taste's files; default $TASTE_DATA_DIR, else
                    commons/data/ocas-taste under $HERMES_HOME (~/.hermes)
    skip_domains    kinds of things to leave out of everything, such as ["hotel"]
    types           only these types of record: any of "place", "preference", "brand", "purchase", "visit"

The files, each of them optional as long as one is there: items.jsonl and signals.jsonl, which
Taste writes, and preferences.jsonl, brands.jsonl, purchases.jsonl and visits.jsonl, which
someone else fills. Their fields are in references/schemas.md.
"""
import argparse
import hashlib
import json
import math
import os
import re
import sys
from datetime import date
from pathlib import Path

OPTIONS = {"data", "skip_domains", "types"}
FILES = {"preference": "preferences.jsonl", "brand": "brands.jsonl", "purchase": "purchases.jsonl", "visit": "visits.jsonl"}
TYPES = ("place", *FILES)
# What makes a line its own when it has no id.
KEYS = {"preference": ("topic", "statement"), "brand": ("brand",), "purchase": ("brand", "item"), "visit": ("place", "city", "address")}
BASIS = {"said": "the user said so", "partly_said": "partly the user's own words", "noted": "noted about the user, not in their own words",
         "worked_out": "worked out, the user didn't say it"}
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()       # not the machine's own language
MONTHS = "January February March April May June July August September October November December".split()
# Versions before 3.8.0 gave a mail without a readable date the moment of the import. Python writes
# such a moment with six digits after the second; a mail, a booking or a calendar never does.
IMPORT_TIME = re.compile(r"T\d\d:\d\d:\d\d\.\d{6}(?!\d)")


def default_data():
    home = Path(os.environ.get("HERMES_HOME") or "~/.hermes").expanduser()
    return os.environ.get("TASTE_DATA_DIR") or str(home / "commons" / "data" / "ocas-taste")


def norm(name) -> str:
    return " ".join(re.findall(r"\w+", re.sub(r"['\u2019]", "", str(name or "").lower())))


def day(value) -> str:
    """The day a value starts with, if it is one of the calendar."""
    try:
        return date.fromisoformat(str(value or "")[:10]).isoformat() if re.match(r"\d{4}-\d{2}-\d{2}", str(value or "")) else ""
    except ValueError:
        return ""


def in_words(value) -> str:
    """2031-02-03 as "Monday 2031-02-03", 2031-02 as "February 2031", and a year as it is."""
    value = str(value or "").strip()
    if day(value):
        return "%s %s" % (DAYS[date.fromisoformat(day(value)).weekday()], day(value))
    m = re.match(r"(\d{4})(?:-(0[1-9]|1[0-2]))?$", value)
    return "" if not m else "%s %s" % (MONTHS[int(m.group(2)) - 1], m.group(1)) if m.group(2) else value


def times(n) -> str:
    return "%d time%s" % (n, "" if n == 1 else "s")


def plain(value) -> str:
    """A field as text: the files hold strings, numbers and lists side by side."""
    if isinstance(value, (list, tuple)):
        return ", ".join(dict.fromkeys(filter(None, map(plain, value))))
    return " ".join(str(value).replace("_", " ").split()) if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


def listed(value) -> list:
    return list(value) if isinstance(value, (list, tuple)) else []


def lines(*pairs) -> str:
    return "\n".join("%s: %s" % (k, v) if k else v for k, v in pairs if v)


def told(d, *names) -> list:
    """What these fields say, on the item itself and in its `metadata`."""
    more = d.get("metadata") if isinstance(d.get("metadata"), dict) else {}
    return [v for v in (plain(x.get(n)) for n in names for x in (d, more)) if v]


def field(d, *names) -> str:
    return next(iter(told(d, *names)), "")


def title_of(d) -> str:
    return plain(d.get("venue_name")) or plain(d.get("name")) or plain(d.get("merchant_name"))


def other_names(d) -> list:
    """What else a place is called: its raw name, and the names of the doubles that were merged into it."""
    out = {norm(n): n for n in map(plain, [d.get("name"), *listed(d.get("aliases"))])}
    return [n for k, n in out.items() if k and k != norm(title_of(d))]


def cities(d) -> list:
    return list(dict.fromkeys(told(d, "city")[:1] + [plain(x["city"]) for x in listed(d.get("locations")) if isinstance(x, dict) and plain(x.get("city"))]))


class Taste:
    def __init__(self, options):
        unknown = set(options) - OPTIONS
        if unknown:
            raise ValueError("unknown option: %s" % ", ".join(sorted(unknown)))
        for name in ("skip_domains", "types"):
            if not isinstance(options.get(name) or [], (list, tuple)) or not all(isinstance(x, str) for x in options.get(name) or []):
                raise ValueError("%s must be a list of texts" % name)
        if set(options.get("types") or ()) - set(TYPES):
            raise ValueError("types can be: %s" % ", ".join(TYPES))
        self.data = Path(options.get("data") or default_data()).expanduser()
        self.skip = {str(d).lower() for d in options.get("skip_domains") or []}
        self.types = [t for t in TYPES if t in (options.get("types") or TYPES)]
        self.kept = (None, None)                             # what the files held, for as long as they don't change

    def _lines(self, name) -> list:
        """Every object in a file that may not be there. A line that is broken, or half written, is passed over."""
        out = []
        if (self.data / name).exists():
            with open(self.data / name, encoding="utf-8") as f:
                for line in f:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(d, dict):
                        out.append(d)
        return out

    def _skipped(self, d) -> bool:
        return str(d.get("domain") or "").lower() in self.skip

    def _all(self) -> list:
        return self._read()[0]

    def _read(self) -> tuple:
        """(every record, how many the option skip_domains leaves out, how many have no name)"""
        there = [f for f in (self.data / n for n in ("items.jsonl", "signals.jsonl", *FILES.values())) if f.exists()]
        if not there:
            raise FileNotFoundError("none of Taste's files is in %s" % self.data)
        stamp = [(f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in there]
        if self.kept[0] != stamp:
            self.kept = (stamp, self._make())
        return self.kept[1]

    def _make(self) -> tuple:
        rows, gone, left_out, unnamed = self._places()       # read in any case: what is left out there is left out everywhere
        if "place" not in self.types:
            rows, left_out, unnamed = [], 0, 0
        for kind in self.types:
            if kind != "place":
                more, skipped, bare = self._more(kind, gone)
                rows, left_out, unnamed = rows + more, left_out + skipped, unnamed + bare
        return sorted(rows, key=lambda r: r["id"]), left_out, unnamed

    def _places(self) -> tuple:
        items, names, others, moved, visits, unnamed = {}, {}, {}, {}, {}, 0
        gone = set()                                         # the names of what is left out
        for d in self._lines("items.jsonl"):
            if d.get("item_id") and title_of(d):
                key = str(d["item_id"])
                items[key] = d
                names.setdefault(norm(title_of(d)), key)
                for n in other_names(d):
                    others.setdefault(norm(n), set()).add(key)
                moved.update({str(m): key for m in listed(d.get("merged_from"))})
            else:
                unnamed += 1
        for s in self._lines("signals.jsonl"):
            title, key = title_of(s), str(s.get("item_id") or "")
            key = key if key in items else moved.get(key, "")
            if key not in items:
                key = names.get(norm(title)) or self._old_name(s, title, others, items) or "name:" + norm(title)
            if key != "name:" and self._skipped(s):
                gone.add(norm(title))
            elif key != "name:":
                items.setdefault(key, {"venue_name": title, "domain": s.get("domain")})
                visits.setdefault(key, []).append(s)
        shown = {k: d for k, d in items.items() if not self._skipped(d)}
        gone |= {norm(n) for k, d in items.items() if k not in shown for n in (title_of(d), *other_names(d))}
        gone |= {norm(title_of(s)) for k, v in visits.items() if k not in shown for s in v}
        gone -= {norm(title_of(d)) for d in shown.values()}
        return [self._place(k, d, visits.get(k, [])) for k, d in shown.items()], gone, len(items) - len(shown), unnamed

    @staticmethod
    def _old_name(s, title, others, items) -> str:
        """The one place that also goes by this name, unless the two are said to be in different cities."""
        found = others.get(norm(title)) or ()
        if len(found) != 1:
            return ""
        key = next(iter(found))
        here, there = {c.lower() for c in cities(s)}, {c.lower() for c in cities(items[key])}
        return "" if here and there and not here & there else key

    @staticmethod
    def _place(key, d, signals) -> dict:
        when, imported, runs = {}, set(), set()
        for s in signals:
            said = [str(s[k]) for k in ("event_date", "date") if day(s.get(k))]
            at = next((day(v) for v in said if not IMPORT_TIME.search(v)), "")
            if at:
                when[at] = s.get("amount") if when.get(at) is None else when[at]
            else:
                imported |= set(map(day, said))
        for v in filter(day, listed(d.get("visit_dates"))):
            if IMPORT_TIME.search(str(v)):
                runs.add(day(v))
            else:
                when.setdefault(day(v), None)
        for v in filter(day, listed(d.get("visit_days"))):   # made from the signals, so a day that rests on an import time only is none
            if day(v) not in imported:
                when.setdefault(day(v), None)
        # An import time says that there was a visit, but not when, and not whether it is one of the others.
        unknown = bool((imported | runs) - set(when))
        days = sorted(when, reverse=True)
        years = {}
        for x in days:
            years[x[:4]] = years.get(x[:4], 0) + 1
        head = "at least once, on a day that isn't known" if unknown and not days else ""
        if days:
            head = "%s%s, last on %s" % ("at least " if unknown else "", times(len(days)), in_words(days[0]))
            head += ", first on %s" % in_words(days[-1]) if len(days) > 1 else ""
        address = field(d, "address", "formatted_address")
        town = [c for c in cities(d) if c.lower() not in address.lower()] + ([] if address else [plain(d.get("state"))])
        level = next((x for x in told(d, "price_level") if x in ("1", "2", "3", "4")), "")
        about = d.get("summary")
        text = lines(
            ("", head),
            ("by year", ", ".join("%s %s" % x for x in years.items()) if len(years) > 1 else ""),
            ("also known as", ", ".join(other_names(d)[:20])),
            ("kind", ", ".join(dict.fromkeys(filter(None, (field(d, x) for x in ("domain", "category", "categories", "cuisine", "style", "vibe")))))),
            ("brand", field(d, "brand", "brands")),
            ("address", address),
            ("city", ", ".join(filter(None, town))),
            ("neighborhood", field(d, "neighborhood")),
            ("price level", "%s of 4" % level if level else field(d, "price_tier")),
            ("rating", field(d, "rating")),
            ("often ordered", field(d, "typical_items")),
            ("about", plain(about.get("text")) if isinstance(about, dict) else plain(about)),
            ("dates", ", ".join(in_words(x) + (" (%.2f)" % when[x] if isinstance(when[x], (int, float)) else "") for x in days[:40])))
        out = {"id": key, "type": "place", "title": title_of(d), "text": text or "no date known"}
        if days:
            out["when"] = days[0]
        changed = max([day(d.get(k)) for k in ("updated_at", "enriched_at", "created_at")] + [day(s.get("created_at")) for s in signals])
        if changed:
            out["updated"] = changed
        link = str(d.get("google_maps_url") or "")
        if link.startswith("https://"):
            out["link"] = link
        return out

    def _more(self, kind, gone) -> tuple:
        """The records of one of the four other files. A later line with the same id takes the place of an earlier one."""
        rows, skipped, unnamed = {}, 0, 0
        for d in self._lines(FILES[kind]):
            title = plain(d.get({"preference": "statement", "purchase": "item", "visit": "place"}.get(kind, kind)))
            if not title:
                unnamed += 1
                continue
            days = sorted(dict.fromkeys(str(x).strip()[:10] for x in [*listed(d.get("dates")), d.get("first"), d.get("last"), d.get("date")] if in_words(x)))
            key = str(d.get("id") or "")
            if not key:
                own = [norm(d.get(k)) for k in KEYS[kind]] + (days[:1] if kind in ("purchase", "visit") else [])
                key = hashlib.sha256("|".join(own).encode()).hexdigest()[:16]
            rows[key] = (d, title, days)
        out = []
        for key, (d, title, days) in rows.items():
            if self._left_out(d, title, gone):
                skipped += 1
                continue
            r = {"id": "%s:%s" % (kind, key), "type": kind, "title": title}
            r["text"] = getattr(self, "_" + kind)(r, d, title, days)
            whole = [x for x in days if day(x)]
            if whole:
                r["when"] = whole[-1]
            if day(d.get("updated_at")):
                r["updated"] = day(d["updated_at"])
            out.append(r)
        return out, skipped, unnamed

    def _left_out(self, d, title, gone) -> bool:
        """In these files a kind is written freely, so "hotel" also leaves out a "hotel stay" and a wish about "hotels"."""
        kinds = " %s " % " | ".join(norm(plain(d.get(k))) for k in ("domain", "kind", "area", "topic"))
        return norm(title) in gone or any(" %s " % w in kinds for s in self.skip if norm(s) for w in (norm(s), norm(s) + "s"))

    @staticmethod
    def _rests_on(d, otherwise) -> str:
        basis = plain(d.get("basis"))
        basis = BASIS.get(basis.lower().replace(" ", "_"), basis) or otherwise
        return basis + (" (%s)" % plain(d["source"]) if plain(d.get("source")) else "")

    @staticmethod
    def _span(d, days, verb="") -> str:
        """When it was, in words: every day if they are listed, else from when to when."""
        if not days:
            return ""
        if len(days) == 1 and days[0] == str(d.get("first") or "")[:10] and not d.get("last"):
            return "%sfrom %s on" % (verb, in_words(days[0]))
        if len(days) == 1:
            return "%son %s" % (verb, in_words(days[0])) if day(days[0]) else "%sin %s" % (verb, in_words(days[0]))
        n = len(days) if listed(d.get("dates")) else d["days"] if isinstance(d.get("days"), int) else 0
        if not listed(d.get("dates")) and day(days[0]) and day(days[-1]) and (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days <= n:
            n = 0                                            # a stay, one day after the other
        if n > 1:
            return "%s%d days, last on %s, first on %s" % (verb and verb + "on ", n, in_words(days[-1]), in_words(days[0]))
        if verb:
            return "%smore than once, last on %s, first on %s" % (verb, in_words(days[-1]), in_words(days[0]))
        return "from %s to %s" % (in_words(days[0]), in_words(days[-1]))

    def _preference(self, r, d, title, days):
        area, topic = plain(d.get("area")), plain(d.get("topic"))
        head = ", ".join(filter(None, (area, topic)))
        short = title if len(title) <= 90 else title[:90].rsplit(" ", 1)[0] + " ..."
        r["title"] = "%s: %s" % (head[:1].upper() + head[1:], short) if head else short
        return lines(("", title), ("about", head), ("signal", plain(d.get("signal"))),
                     ("rests on", self._rests_on(d, "not noted where this comes from")), ("noted", self._span(d, days)))

    def _brand(self, r, d, title, days):
        guess = "not noted where this comes from" if not days else "a guess from one order" if len(days) == 1 else \
            "bought %sthe user didn't say it" % ("%s, " % times(len(days)) if listed(d.get("dates")) else "more than once, ")
        return lines(("signal", plain(d.get("signal"))), ("kind", plain(d.get("kind"))), ("evidence", plain(d.get("evidence"))),
                     ("rests on", self._rests_on(d, guess)), ("dates", self._span(d, days)))

    def _purchase(self, r, d, title, days):
        kept = {True: "kept", False: "sent back"}.get(d["kept"], plain(d["kept"])) if isinstance(d.get("kept"), (bool, str)) else ""
        return lines(("", self._span(d, days, "bought ")), ("brand", plain(d.get("brand"))), ("kind", plain(d.get("kind"))), ("kept", kept),
                     ("note", plain(d.get("note"))), ("rests on", self._rests_on(d, "an order; it doesn't show that the user likes it")))

    def _visit(self, r, d, title, days):
        address, city = plain(d.get("address")), plain(d.get("city"))
        listed_days = [x for x in days[::-1] if day(x)][:40] if len(days) > 2 else []
        return lines(("", self._span(d, days)), ("kind", plain(d.get("kind"))), ("address", address),
                     ("city", city if city.lower() not in address.lower() else ""), ("note", plain(d.get("note"))),
                     ("rests on", self._rests_on(d, "not noted where this comes from")), ("dates", ", ".join(map(in_words, listed_days))))

    def describe(self):
        return {"interface": 1, "name": "taste", "version": "1.1", "title": "Places, purchases and preferences",
                "about": "Restaurants, stays, shops and other things the user went to, ordered or bought, and when; what they like and avoid, and what that rests on.",
                "record_types": list(self.types), "supports": ["describe", "health", "get", "search", "changes"],
                "suggest": {"by_date": True, "cards": True}}

    def health(self):
        rows, left_out, unnamed = self._read()
        days = [r["when"] for r in rows if r.get("when")]
        first = min(days, default="")
        cover = {"left_out": left_out, "unnamed": unnamed, **({"from": first} if first else {})}
        return {"ok": True, "records": len(rows), "as_of": max((r.get("updated") or r.get("when") or "" for r in rows), default=""),
                "detail": "%d without a known day" % (len(rows) - len(days)), "coverage": cover}

    def get(self, id):
        return next((r for r in self._all() if r["id"] == str(id)), None)

    def search(self, query, limit=20, type=None):
        """Records with the words of the query, those with more of them and with rare ones first, then the latest."""
        if type and type not in self.types:
            return []
        words = list(dict.fromkeys(norm(query).split()))
        words = [w for w in words if len(w) > 2] or words
        rows = [r for r in self._all() if not type or r["type"] == type]
        hay = [(" " + norm(r["title"]), " " + norm(r["text"])) for r in rows]      # a word counts from its start
        words = [" " + w for w in words]
        worth = {w: math.log(1 + len(rows) / (1 + sum(w in t or w in b for t, b in hay))) for w in words}
        scored = [(sum(worth[w] * (3 * (w in t) + (w in b)) for w in words) * sum(w in t or w in b for w in words), r) for (t, b), r in zip(hay, rows)]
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
    ap = argparse.ArgumentParser(description="Read places, purchases and preferences as JSON. It never changes one.")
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
