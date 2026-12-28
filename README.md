# ⚙️ Taste

  <img src="./assets/readme/hero.jpg" width="100%" alt="Taste">

Learns what you like from where you really ate, stayed and shopped, and suggests new places that fit.

**Skill name:** `ocas-taste`
**Version:** 3.9.0
**Layer:** data-science
**Author:** Indigo Karasu

---

## 📖 Overview

Taste reads your order and booking emails and your calendar. If you set them up, it also reads restaurant and shop charges from your bank (through [Styx](https://github.com/indigokarasu/styx)), your recent Spotify plays, and menu pages you list. It looks places up in Google Places and recommends new ones that respect your dietary restrictions, each with the reason.

- **Access is read-only:** `gmail.readonly` and `calendar.readonly` are enough. It never changes your mail, calendar, token files or Styx's data.
- **What leaves your machine:** the name and city of a place, sent to Google Places. An outside email classifier can be switched on in `config.json`. It is off by default.
- **Background jobs** are created only after you say yes.
- **Your data** stays in Taste's own folder.

---

## 🔧 Capabilities

- `taste.scan` — scan the user's email and calendar for consumption signals; extract, deduplicate, and promote to signals; queue new items for enrichment
- `taste.scan.calendar` — scan Google Calendar for consumption signals (restaurant reservations, hotel bookings, travel); use for historical backfill of calendar data
- `taste.scan.report` — summarize last scan: extractions processed, signals created, cancellations, dedup matches pending review
- `taste.ingest.signal` — manually record a consumption signal (purchase, visit, play, watch, stay)
- `taste.enrich.item` — enrich an item with taste-relevant attributes via Google Maps lookup and web search
- `taste.query.recommend` — generate recommendations grounded in consumption history, enriched attributes, and frequency patterns; respects dietary restrictions; only suggests new places
- `taste.query.serendipity` — find novel but defensible cross-domain connections
- `taste.model.status` — return model state: signal count, domains active, enrichment coverage, staleness
- `taste.report.weekly` — generate a weekly taste pattern summary
- `taste.journal` — write journal for the current run; called at end of every run
- `taste.sync.spotify` — pull recent Spotify listening history via `scripts/spotify_history_puller.py` and save them as music signals. Optional: it needs you to connect Spotify once with `scripts/spotify_auth_helper.py`

### Settings

In `config.json` in the data folder (see `references/config.default.json`):

- `default_city`: added to a lookup when a place has no city
- `strip_cities`: names to remove from the end of a place, as in "Cafe X - Fakeville"
- `exclude_event_keywords`: calendar events to skip
- `user_preferences`: dietary restrictions and dislikes

---

## 🔌 Use it from any agent

Taste needs its own setup to collect signals, but anything can read them. This prints matching places as JSON, with how often and when, and changes nothing:

```bash
python3 scripts/taste_connector.py search '{"query": "noodles"}' --options '{"data": "/path/to/ocas-taste"}'
```

`data` is the folder with Taste's files. To keep a kind of thing out of every answer, add `"skip_domains": ["hotel"]`. To read only some types of record, add `"types": ["place", "visit"]`.

Besides `items.jsonl` and `signals.jsonl`, which Taste writes, the connector reads four files that you or your agent can fill: `preferences.jsonl`, `brands.jsonl`, `purchases.jsonl` and `visits.jsonl`. Then it can also answer "which ferry line do I avoid" and "have I been to Fakeville". Each answer says what it is based on. The fields are in [references/schemas.md](references/schemas.md#files-that-others-fill).

The other methods are `get`, `changes`, `health` and `describe`. They are the connector interface of [Chronicle](https://github.com/indigokarasu/chronicle-agent-context-and-memory/blob/main/docs/connectors.md), so Chronicle can search your places together with everything else it knows, from Hermes, Claude or any other agent. Taste works without Chronicle.

---

## 📊 Outputs

See `SKILL.md` for outputs, journals, and persistence rules.

---

## 📄 Files

| File | Purpose |
|---|---|
| `SKILL.md` | Skill definition |
| `references/` | Supporting documentation |
| `scripts/` | Helper scripts |


## Changelog

See [CHANGELOG.md](CHANGELOG.md).

---

## 📚 Documentation

Read `SKILL.md` for operational details, schemas, and validation rules.

Read `references/` for detailed specifications and examples.


---

## 📄 License

MIT License — see `LICENSE` for details.