# Taste Schemas

## ConsumptionSignal
```json
{
  "signal_id": "string",
  "timestamp": "string — ISO 8601",
  "domain": "string — music|restaurant|book|movie|product|travel|event",
  "item": {
    "name": "string",
    "metadata": {
      "order_id": "string|null",
      "source_service": "string|null — doordash|instacart|good_eggs|tock|opentable|yelp|amazon|booking|manual|calendar",
      "items_ordered": [{"name": "string", "quantity": "number|null", "price": "number|null"}],
      "total_amount": "number|null",
      "currency": "string|null",
      "location": {"name": "string|null", "city": "string|null", "address": "string|null"},
      "party_size": "number|null",
      "event_date": "string|null — ISO 8601, when the consumption occurred"
    }
  },
  "strength": "number — 0.0 to 1.0",
  "source": "string — purchase|visit|play|watch|stay|manual|email_extraction|calendar_extraction",
  "source_extraction_id": "string|null — links back to ExtractionRecord if from email/calendar scan"
}
```

All `item.metadata` fields are optional. Manually ingested signals may have none; email-extracted signals will typically have `source_service`, `order_id`, and `event_date` at minimum.

## ExtractionRecord

Intermediate record between raw email/calendar event and final ConsumptionSignal. Stored in `extractions.jsonl`. Enables deduplication across confirmation/reminder/cancellation chains before promotion to signal.

```json
{
  "extraction_id": "string — ext_{uuid7}",
  "timestamp": "string — ISO 8601, when extraction occurred",
  "source_type": "string — email|calendar",
  "source_message_id": "string|null — message_id from email",
  "source_calendar_event_id": "string|null — calendar event ID",
  "source_service": "string — doordash|instacart|good_eggs|tock|opentable|yelp|amazon|booking|hotel|unknown",
  "email_type": "string — confirmation|reminder|update|cancellation|receipt|unknown",
  "extraction_confidence": "number — 0.0 to 1.0",
  "extracted_data": {
    "venue_or_item_name": "string",
    "domain": "string — restaurant|product|travel|event",
    "event_date": "string|null — ISO 8601",
    "order_id": "string|null",
    "confirmation_number": "string|null",
    "items": [{"name": "string", "quantity": "number|null", "price": "number|null"}],
    "total_amount": "number|null",
    "currency": "string|null",
    "location": {"name": "string|null", "city": "string|null", "address": "string|null"},
    "party_size": "number|null",
    "cancelled": "boolean — true if this email/event represents a cancellation"
  },
  "dedup_key": "string — composite key: {source_service}:{order_id|confirmation}:{event_date}:{venue_normalized}",
  "dedup_state": "string — distinct|possible_match|confirmed_same",
  "promoted_to_signal_id": "string|null — set when promoted to ConsumptionSignal"
}
```

### Dedup states

- **distinct**: No other extraction shares this dedup_key. Safe to promote.
- **possible_match**: Partial key overlap (e.g., same venue + similar date but different order_id). Preserved for manual review; never auto-merged.
- **confirmed_same**: Another extraction with the same dedup_key exists (e.g., confirmation + reminder for same reservation). Only the richest record (usually receipt or confirmation) is promoted; others marked `confirmed_same`.

### Cancellation handling

If any extraction in a dedup group has `cancelled: true`, the entire group is excluded from signal promotion. The extractions are still stored for audit.

## Recommendation
```json
{
  "item": {
    "name": "string",
    "domain": "string",
    "metadata": "object"
  },
  "confidence": "string — high|med|low",
  "because": [
    {
      "consumed_item": "string",
      "link": "string — why this connects",
      "evidence_ref": "string — signal_id"
    }
  ],
  "novelty_check": {
    "previously_visited": "boolean — must be false unless seasonal_menu_change is true",
    "seasonal_menu_change": "boolean — true only if menu change detected for seasonal venue"
  },
  "dietary_check": {
    "compatible": "boolean — must be true",
    "restrictions_verified": ["string — which restrictions were checked"]
  }
}
```

### Recommendation rules

- **Never recommend places the user has already been.** Exception: venues with highly seasonal menus where a menu change has been detected.
- **Always verify dietary compatibility.** Never recommend a venue that conflicts with the user's stated dietary restrictions or preferences (from `config.json` → `user_preferences`).
- **Novelty with guardrails.** Novel suggestions that violate dietary restrictions are worse than no suggestion.

## ItemRecord
```json
{
  "item_id": "string",
  "name": "string",
  "domain": "string",
  "metadata": {
    "source_services": ["string — which services this item was seen from"],
    "locations": [{"name": "string|null", "city": "string|null", "address": "string|null"}],
    "avg_order_value": "number|null",
    "typical_items": ["string — commonly ordered items at this venue"],
    "cuisine": ["string — e.g., japanese, italian, mexican"],
    "price_level": "number|null — 1 (budget) to 4 (fine dining)",
    "neighborhood": "string|null",
    "city": "string|null",
    "vibe": ["string — e.g., casual, romantic, lively, intimate"],
    "rating": "number|null — from Google Maps",
    "maps_place_id": "string|null",
    "hotel_class": "number|null — star rating for hotels",
    "style": ["string — e.g., boutique, resort, business"],
    "price_tier": "string|null — budget|mid|upscale|luxury",
    "category": "string|null — product category for Amazon items",
    "brand": "string|null"
  },
  "first_seen": "string — ISO 8601",
  "last_seen": "string — ISO 8601",
  "signal_count": "number",
  "visit_dates": ["string — ISO 8601, each consumption date"],
  "visit_days": ["string, optional: YYYY-MM-DD, the days of the item's signals, each once"],
  "aliases": ["string, optional: other names, such as those of doubles that were merged into this item"],
  "merged_from": ["string, optional: the item_id of each of those doubles"],
  "enriched": "boolean",
  "enriched_at": "string|null — ISO 8601"
}
```

### Enrichment

ItemRecords start with `enriched: false`. After entity enrichment (looking up venue on Google Maps, web search as backup), taste-relevant attributes are populated and `enriched` is set to `true`. Enrichment is what turns a raw venue name into a profile the recommendation engine can reason over.

**Restaurant enrichment targets:** `cuisine`, `price_level`, `neighborhood`, `city`, `vibe`, `rating`, `maps_place_id`

**Hotel enrichment targets:** `hotel_class`, `style`, `neighborhood`, `city`, `price_tier`, `rating`, `maps_place_id`

**Product enrichment targets:** `category`, `brand`, `price_tier`

## LinkRecord
```json
{
  "link_id": "string",
  "item_a_id": "string",
  "item_b_id": "string",
  "link_type": "string — same_cuisine|same_neighborhood|same_price_tier|same_style|cross_domain|manual",
  "strength": "number — 0.0 to 1.0",
  "evidence_refs": ["string — signal_ids or enrichment attributes that justify this link"]
}
```

Links are built from enriched attributes. Two restaurants sharing `cuisine: japanese` and `price_level: 3` get a link. Links drive recommendation discovery.

## ModelStatus
```json
{
  "timestamp": "string",
  "total_signals": "number",
  "total_items": "number",
  "total_enriched": "number",
  "domains_active": ["string"],
  "staleness_summary": "object",
  "top_items_by_domain": "object",
  "last_scan_timestamp": "string|null",
  "extractions_pending_review": "number"
}
```

## WeeklyReport
```json
{
  "report_id": "string",
  "period_start": "string",
  "period_end": "string",
  "new_signals": "number",
  "emerging_patterns": ["string"],
  "recommendations_generated": "number",
  "items_enriched": "number",
  "taste_profile_summary": {
    "top_cuisines": ["string"],
    "preferred_price_range": "string|null",
    "favorite_neighborhoods": ["string"],
    "frequency_highlights": ["string — e.g., 'Ordered from X 5 times this month'"]
  }
}
```

## Files that others fill

Taste itself doesn't write these four files. The user, an agent or a script can put them in the same folder, and `scripts/taste_connector.py` reads them. All are optional. Write one only when the user wants it: they say more about a person than a list of restaurants.

Each line is one JSON object. Only the field marked "needed" has to be there. Fields that aren't listed here are ignored, and so is a broken line.

| File | Record type | Needed | Also |
|---|---|---|---|
| `preferences.jsonl` | `preference` | `statement` | `area`, `topic`, `signal`, `date` |
| `brands.jsonl` | `brand` | `brand` | `kind`, `signal`, `evidence`, `dates` |
| `purchases.jsonl` | `purchase` | `item` | `brand`, `kind`, `dates`, `kept`, `note` |
| `visits.jsonl` | `visit` | `place` | `kind`, `city`, `address`, `dates`, `days`, `note` |

Fields that all four can have:

- `id`: text that stays the same when the line changes. Without it, the connector makes one from the needed field, with the topic, brand, city, address or first day where there is one. A later line with the same id takes the place of the earlier one.
- `basis`: what the record is based on. `said` (the user said so), `partly_said`, `noted` (someone noted it) or `worked_out`, or your own words. Without it, a brand says how often it was bought, and a purchase says that an order doesn't show that the user likes it.
- `source`: where it comes from, such as "a chat" or "the calendar".
- The day or days: `date` for one, `dates` for a list, or `first` and `last`. A day is `2031-02-03`. A month (`2031-02`) or a year is fine when no more is known. Days in these files are taken as they stand.
- `domain`, or else `kind` and `area`: what `skip_domains` looks at.

`signal` is free text, such as "likes", "prefers", "avoids" or "buys often". `kept` is true, false or text. `days` is a number, for when only the first and the last day are listed.

```json
{"id": "p1", "area": "travel", "topic": "seats", "statement": "Sits facing backwards on trains.", "basis": "said", "source": "a chat", "date": "2031-02"}
{"brand": "Pretend Ferries", "kind": "ferry line", "signal": "avoids", "evidence": "Two missed crossings.", "basis": "said", "date": "2031-03-02"}
{"item": "Stone birdbath", "brand": "Sample Birdbaths", "kind": "home", "date": "2031-01-20", "kept": false, "note": "May be a gift."}
{"place": "Fakeville Museum of Kites", "kind": "museum", "city": "Fakeville", "dates": ["2030-07-04", "2031-05-06"], "basis": "worked_out", "source": "the calendar"}
```

(One line from each file.)

### What the connector leaves out

- `skip_domains` takes words. In `items.jsonl` and `signals.jsonl` a word has to be the whole `domain`. In the four files it is enough that the word stands in the kind, the area or the topic, so `"hotel"` also leaves out a "hotel stay". A place that is left out is also left out of `visits.jsonl` by its name. Free text, such as a note that names a hotel, isn't searched for it.
- A time with six digits after the second, such as `2031-09-19T09:03:11.123456`, is the moment of an import and no visit (`scan_historical_date_bug.md`). In `items.jsonl` and `signals.jsonl` it doesn't count as a day.
