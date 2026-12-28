---
description: Builds a taste model from what the user really did, and recommends new
  places that respect their dietary restrictions. Reads order and booking emails and
  Google Calendar and, when set up, restaurant and shop charges from the user's bank
  (through Styx), Spotify plays, and menu pages the user lists. Looks places up in
  Google Places, which receives each place's name and city. Can link places to
  Chronicle. Access is read-only, and background jobs run only after the user agrees.
  Not for generic search, editorial top-10 lists, or ad-copy.
includes:
- references/**
- evals/**
- scripts/**
license: MIT
metadata:
  author: Indigo Karasu (indigokarasu)
  version: "3.9.0"
  hermes:
    category: data-science
    config:
      - key: SPOTIFY_REFRESH_TOKEN
        description: Optional. Refresh token for reading recent Spotify plays
        default: ""
      - key: GOOGLE_PLACES_API_KEY
        description: Google Places API key used by Styx delta ingestion (no OAuth)
        default: ""
      - key: GOOGLE_CREDS_DIR
        description: Folder with Google token files, read and never written
        default: ~/.google_workspace_mcp/credentials
    tags:
    - preferences
    - recommendations
    - consumption-signals
    - OCAS-core
name: ocas-taste
source: https://github.com/indigokarasu/taste
tags:
- preferences
- recommendations
- behavior
- consumption
- OCAS-core
triggers:
- taste model
- consumption signals
- user preferences
- behavioral taste
- preference profile
---

Taste builds a personalized taste model from real consumption signals — purchases, restaurant visits, food delivery orders, hotel stays, music plays, movie watches. It reads them from the sources below, enriches venue entities with taste-relevant attributes, and applies temporal decay so recent behavior outweighs stale history. Every recommendation names the prior consumption that justifies it, respects dietary restrictions, and only suggests places the user hasn't been.

**Support files:** `references/support-file-map.md` says when to read each bundled file.

## What it reads, sends and writes

- **Reads:** Gmail and Calendar (`gmail.readonly`, `calendar.readonly`), and Styx's merchant and bank transaction databases (opened read-only). Optional: Spotify plays, menu pages the user lists.
- **Sends:** a place's name and city to Google Places. With `email_scan.use_jev` on (default off), the subject and first 600 characters of unclear emails to the JEV classifier.
- **Writes:** its own data folder only. It never changes Google token files, Styx or other skills. `spotify_auth_helper.py` saves a Spotify token there, readable only by its owner, when the user connects Spotify. Linking places into Chronicle's database happens only when the user asks.
- **Schedules** nothing by itself. Offer a job, and create it when the user says yes (`references/automation.md`).
- **A refused approval is a stop.** Scheduled runs use only the scripts that ship with this skill; if one isn't enough, write nothing, record `degraded: approval_required` and tell the user.

## Interactive Menu

Interactively: present the two-level menu in `references/interactive-menu.md`.

## When to Use

- Scanning email and calendar for consumption signals (bookings, delivery orders, hotel stays, purchases)
- Personalized recommendations grounded in real prior behavior (example: "You liked X, try Y because...")
- Cross-domain discovery and "What else would I like" reasoning with named evidence
- Enriching venue/item entities with taste-relevant attributes
- Taste model status checks; weekly taste pattern summaries
- Styx→Taste delta ingestion (new restaurant transactions from bank data)

## When NOT to Use

- Generic web research — use Sift
- Editorial/top-10 style recommendations without personalization
- Ad-copy or sales-oriented product suggestions
- Inference of sensitive identity traits from behavior

## Responsibility boundary

Taste owns behavior-driven preference modeling, signal extraction, entity enrichment, and evidence-backed recommendations. It does not own: web research (Sift), social graph (Weave), pattern analysis, browsing interpretation (Thread).

## Ontology types

**Place** (venues), **Thing/DigitalArtifact** (consumed media → ItemRecords), **Concept/Action** (signal types), **Concept/Idea** (cuisines, genres), **Entity/Person** (chefs, artists). Types: `spec-ocas-ontology.md`; schemas: `references/schemas.md`, also for the optional `preferences.jsonl`, `brands.jsonl`, `purchases.jsonl` and `visits.jsonl`, written only when the user wants them. The model lives in `{agent_root}/commons/data/ocas-taste/`.

## Commands

- `taste.scan` — email + calendar scan; extract, dedup, promote, queue enrichment
- `taste.scan.calendar` — calendar-only scan; historical backfill
- `taste.scan.report` — summarize last scan (extractions, signals, cancellations, dedup matches)
- `taste.ingest.signal` — record a signal by hand (purchase, visit, play, watch, stay)
- `taste.enrich.item` — enrich an item via Google Maps + web search
- `taste.query.recommend` — grounded recommendations; restrictions respected; new places only
- `taste.query.serendipity` — novel cross-domain connections
- `taste.model.status` — counts, domains, enrichment coverage, staleness
- `taste.report.weekly` — weekly taste pattern summary
- `taste.journal` — write the run journal (end of every run)
- `taste.sync.spotify` — optional; recent plays via `scripts/spotify_history_puller.py` once the user has connected Spotify

`taste.update` is retired. This skill never updates or patches its own files; report a bug instead.

## Scripts and runtime

Run the scripts with a Python that has `googleapiclient`, usually `/usr/bin/python3`. Data: `$TASTE_DATA_DIR`, else `commons/data/ocas-taste` under `$AGENT_ROOT` (`~/.hermes`). Every script supports `--help`. Key entry points: `taste_scan.py` (scan/incremental/historical/calendar), `taste_full_enrich.py` (Styx→Taste pipeline), `styx_delta_corrected.py` (daily delta), `verify_taste_delta.py` (post-write integrity), `safe_taste_dedup.py` (Styx-safe dedup), `taste_enrich_fix.py` (persist `enriched: true`). Full matrix: `references/script_inventory.md`.

## Workflows

All workflows follow **extract → dedup → enrich → recommend**.

### Email/calendar scan (`taste.scan`)

**Pre-flight:**
- [ ] Sign-in per `references/api_auth.md`: the user's account, never the agent's, for email.
- [ ] 0-byte token or `invalid_grant` → `references/cron_failure.md`; report it, don't skip silently.

**Extract / normalize / persist:**
- [ ] Gmail query form `({sender_query}) after:{date_str}`; enumerate writable calendars (`accessRole in ('owner','writer')`), not just `primary`.
- [ ] Drop records with empty `venue_name`; strip `Reservation at ` prefixes and the `strip_cities` from `config.json`; classify email_type.
- [ ] Dedup key `{service}:{normalized_venue}:{event_date[:10]}`; exclude cancellations; promote to ConsumptionSignals; update ItemRecords; write journal.
- [ ] Empty scan still writes an evidence record (`not_activity_reason: no_new_signals`); partial parse failures log and continue.

Sender allowlist + extraction rules: `references/email_extraction.md`.

### Styx delta ingestion (`taste.styx.delta`)

Pull new Styx transactions not yet in Taste, enrich via Google Places, persist. **Standalone — no Google OAuth** (`GOOGLE_PLACES_API_KEY`); works when email/calendar auth is broken. Full procedure: `references/styx_delta.md`.

**⚠️ CRITICAL — dedup by canonical `place_id`, NOT by name:** near-names like "Sample Tacos" and "Sample Tacos Cantina" can share one `place_id`; a name-only check silently creates duplicates. If the `place_id` exists, **LINK** the signal to that item (bump `visit_count`, append `visit_dates`, recompute `avg_amount`); otherwise create exactly one canonical item. **Then run `scripts/verify_taste_delta.py`** — "N created" is testimony, not proof. Recipe: `references/styx_delta_placeid_dedup.md`.

### Enrichment (`taste.enrich.item`)

1. Look up unenriched items with `taste_enrich_fix.py` (Google Places); extract attributes per `references/enrichment.md`.
2. Fill gaps with web search (Sift `--format=concise` if available; else local SearXNG `http://localhost:8888` or plain search — never fail over a missing Sift).
3. Update ItemRecord metadata, set `enriched: true` + `enriched_at`, create LinkRecords, persist.

**⚠️ Dedup uses `venue_name`, not `name`.** `taste_full_enrich.py` may not save `enriched: true`: count `not i.get('enriched',False)` afterwards and, if unchanged, use `taste_enrich_fix.py`.

### Signal ingestion (`taste.ingest.signal`)

Normalize input, validate domain/structure, persist signal, create/update ItemRecord, queue enrichment if new, write journal.

### Recommendation (`taste.query.recommend`)

1. Load active signals; apply temporal decay (`references/signal_policy.md`) and strength bonuses (`references/strength_model.md`); rank and identify patterns.
2. Search external sources (Michelin, local food press and guides) for candidates matching patterns (`references/recommendation_analysis.md`).
3. Cross-reference every candidate against the visited set — never recommend a venue in signal history; verify dietary restrictions.
4. Format per `references/recommendation_style.md`; cite specific consumed items; write journal.

Edge cases: no enriched items → scan first; all candidates visited → widen radius and say so; zero venues fit restrictions → report honestly.

## Cron fallback

Full fallback procedure: `references/cron_failure.md`. Key points: `invalid_grant` or an empty token file → the user has to sign in again, no retry helps; say so in the scan report; **Styx delta still runs** when auth fails (separate API key).

## Operating invariants

- Evidence-first: recommendations cite specific consumed items
- Discovery-only: never recommend places already visited (exception: seasonal menu changes)
- Dietary safety: never recommend venues that conflict with stated dietary restrictions
- Signal decay: older signals degrade unless reinforced; repeats are strong
- No speculative identity inference from taste signals
- Explainability: every recommendation links to prior consumption
- First-party signals outrank enriched metadata
- Confidence reflects actual evidence strength, not rhetorical certainty
- Always use the user's email account, never the agent's account

## Model internals

- **Weighting/decay:** `references/signal_weighting.md` + `references/strength_model.md`
- **Recovery:** `references/recovery.md` (gap detection, degraded mode)
- **Storage layout:** `references/storage_layout.md` (two-store signals/items architecture)
- **Initialization:** `references/initialization.md` (`taste.init`, first invocation)
- **Journal:** `references/journal.md` — all runs write observation journals

## Historical Backfill

For gap-filling historical consumption signals:

- Run `taste_scan.py scan-historical N` / `scan-calendar N` in bounded chunks; filter calendar results aggressively (positive: restaurant/dinner/lunch; negative: appointment/meeting/zoom) — otherwise ~70% are noise. Neither runs Styx delta or enrichment.
- Dedup after: `safe_taste_dedup.py --dry-run`, then apply; verify with `wc -l`.
- Many old signals dated within one minute came from versions before 3.8.0: `references/scan_historical_date_bug.md`.

## Dispatch-triggered scan (cron/dispatch)

When the dispatcher fires `taste_new_data`, or a scheduled scan starts:

1. **Run `taste_scan.py scan-incremental 24`** (email only) and check that it says `Initialized Gmail and Calendar with operator_email.json`.
2. **Run `safe_taste_dedup.py --dry-run`** and read what it would collapse before running it for real.
3. **Never run `dispatch_taste_dedup.py` on a store with Styx signals.** It keys on `event_date`, which they don't have, and deletes all but one per venue.
4. **Verify counts** with `wc -l signals.jsonl items.jsonl`.

Full procedure: `references/dispatch-triggered-scan.md`. Token files need no repair before a scan: `references/token-repair.md`.

## Error Handling

| Failure | Detection | Response |
|---|---|---|
| Token `invalid_grant` / 0-byte file | Scan error; `wc -c` | The user signs in again (`references/cron_failure.md`) |
| Tool call refused for approval | Refusal message | Stop, record `degraded: approval_required`, tell the user |
| Scan reports 0 signals, no error | `config.json` missing `email_sources` | Restore the config; calendar scan is independent |
| Enrichment "succeeds", items stay unenriched | Count `not i.get('enriched',False)` | `taste_enrich_fix.py` |
| Styx delta reports "N created" | `verify_taste_delta.py` | Reconcile per `references/styx_delta_placeid_dedup.md` |

## Gotchas

Full list: `references/gotchas.md` — read before any scan, delta, enrichment, or backfill. Highest-stakes rules:

- **Wrong-account fallback:** 0-byte/invalid tokens silently fall back to the agent's account; verify the `Initialized Gmail and Calendar with <file>` line.
- **`place_id` dedup:** compare canonical `place_id`, never normalized name/item_id.
- **`taste_full_enrich.py` schema drift** (`item-{safe_name}` ids, `strength` not `signal_type`, `domain: 'restaurant'`): for daily runs use `styx_delta_corrected.py`, then `taste_enrich_fix.py`.
- **`taste_scan.py status` shows 0:** it looks in the default data folder; set `TASTE_DATA_DIR`.
- **Same place, same day, different amounts** are real visits. Never collapse them.
