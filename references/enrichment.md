# Entity Enrichment

How Taste enriches raw venue and item names into taste-relevant profiles.

## Why enrichment matters

A raw signal like "visited Cafe X" or "ordered from Oolong House" is just an identifier. To build a meaningful taste model and generate useful recommendations, Taste needs to know *what kind of place* Cafe X is — its cuisine, price point, neighborhood, vibe. Enrichment turns identifiers into profiles that the recommendation engine can reason over.

Without enrichment, Taste can only say "you visited Cafe X 4 times." With enrichment, it can say "you gravitate toward Mediterranean restaurants in the $$$ range near the harbor, so you might like Example Market's kitchen."

## When to enrich

After promoting an ExtractionRecord to a ConsumptionSignal, check the associated ItemRecord. If `enriched: false`, queue it for enrichment. Enrichment happens as part of the `taste.enrich.item` command, which can be called:
- Automatically after `taste.scan` for newly created items
- Manually for any item in the model

## Enrichment sources (in order)

1. **Google Maps** — primary source. Look up the venue/item on Google Maps and extract structured attributes (cuisine, price level, rating, neighborhood, category, etc.)
2. **Web search** — backup. If Google Maps data is insufficient or the item isn't a physical venue (e.g., Amazon products), use web search to fill gaps.

## What to extract per domain

### Restaurants

| Attribute | Source | Description |
|-----------|--------|-------------|
| `cuisine[]` | Google Maps categories, web | e.g., ["japanese", "izakaya"], ["italian", "pizza"] |
| `price_level` | Google Maps | 1 (budget) to 4 (fine dining) |
| `neighborhood` | Google Maps address | e.g., "Harbor", "Old Town" |
| `city` | Google Maps address | e.g., "Fakeville", "Exampleton" |
| `vibe[]` | Google Maps reviews summary, web | e.g., ["casual", "lively"], ["intimate", "romantic"] |
| `rating` | Google Maps | Numeric rating |
| `maps_place_id` | Google Maps | For future lookups and dedup |
| `seasonal_menu` | Web search | Whether the venue has a seasonal/rotating menu (relevant for re-recommendation exception) |

### Hotels

| Attribute | Source | Description |
|-----------|--------|-------------|
| `hotel_class` | Google Maps, web | Star rating (1-5) |
| `style[]` | Web search, reviews | e.g., ["boutique", "design"], ["resort", "spa"] |
| `neighborhood` | Google Maps address | Local area name |
| `city` | Google Maps address | City name |
| `price_tier` | Google Maps, web | budget, mid, upscale, luxury |
| `rating` | Google Maps | Numeric rating |
| `maps_place_id` | Google Maps | For future lookups |

### Products (Amazon, etc.)

| Attribute | Source | Description |
|-----------|--------|-------------|
| `category` | Web search, product page | e.g., "kitchen appliance", "book", "electronics" |
| `brand` | Extraction data, web | Brand name |
| `price_tier` | Order amount vs category median | budget, mid, premium |

### Food delivery items (DoorDash, Instacart, Good Eggs)

For delivery orders, enrich the *restaurant or store*, not individual menu items:
- DoorDash: enrich the restaurant (same as restaurant enrichment above)
- Instacart: enrich the store (e.g., "Example Market" → organic grocery, neighborhood)
- Good Eggs: enrich the producer/farm when identifiable, otherwise the category

## Filtering out non-restaurant merchants

Before enriching, check if the merchant name is a known payment processor, delivery platform, or other non-food entity:

**Skip list** — do NOT enrich these (they are not restaurants/hotels):
- Payment processors: "Toast", "Square", "Stripe", "PayPal", "Venmo", "Zelle", "Cash App"
- Delivery platforms: "DoorDash", "Uber Eats", "GrubHub", "Postmates", "Instacart", "Deliveroo", "Just Eat", "Seamless"
- Ride-sharing: "Uber" (not a restaurant despite food delivery association)
- Skip categories: `transport`, `parking`

**Exception list** — these contain skip words but ARE real restaurants:
- A cafe called "Toast & Tea" (contains "toast")
- A bar that shares its name with a payment app: check the Styx category and the Places match

**When a processor gets in anyway:** a lookup can match a processor to a venue with the same name. If the user says it isn't a place they went to, remove the item and its signals from Taste. Leave Styx's data alone and report the wrong match there.

## Enrichment workflow

1. Look up the item name + city on Google Maps
2. Extract available attributes from the Maps result
3. If key attributes are missing (especially cuisine, price_level for restaurants), run a web search
4. Update the ItemRecord metadata with enriched attributes
5. Set `enriched: true` and `enriched_at` to current timestamp
6. After enrichment, evaluate whether new LinkRecords should be created between this item and other enriched items sharing attributes (same cuisine, same neighborhood, same price tier, etc.)

## Link generation from enrichment

When an item is enriched, compare its attributes against other enriched items to create or strengthen LinkRecords:

- **same_cuisine**: Two restaurants sharing a cuisine type
- **same_neighborhood**: Two venues in the same neighborhood
- **same_price_tier**: Venues at the same price level
- **same_style**: Hotels with overlapping style tags
- **cross_domain**: A restaurant and a travel destination linked by cuisine/culture (e.g., Japanese restaurant visits → Japan travel suggestion)

Link strength is proportional to the number of shared attributes. Two restaurants sharing cuisine + neighborhood + price level get a stronger link than two sharing only cuisine.

## Same-day signal dedup

When the same restaurant appears via multiple sources (email + calendar + styx) on the same date, the enrichment pipeline creates duplicate signals. After enrichment, dedup by `(normalized_name, date)` keeping only one signal per group:

Source priority (keep highest): `styx` > `styx_places` > `calendar` > `email` > `enrichment`

Run: `python3 scripts/clean_signals.py <data-dir>/signals.jsonl`

## Re-enrichment

Items may be re-enriched if:
- `enriched_at` is older than 180 days (attributes may have changed)
- The item has missing key attributes that a new lookup might fill
- The user manually requests re-enrichment

Re-enrichment overwrites stale attributes but preserves `first_seen` and `visit_dates`.