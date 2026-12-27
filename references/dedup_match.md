# Matching places: normalization pitfalls

Names and places in the examples are made up.

## Which key to use

The unique id of a place is its Google `place_id`. Names are a fallback, used only for rows that have none.

- **Never dedup on name first.** Two different places can normalize to one name, and one brand can have several branches (Cafe X, Cafe X Leaf Street). Use `place_id`, and exact normalized names only for rows without one.
- **Slugs break.** `item-<slug>` ids made from names change with any rename. They aren't stable ids.

## Rows without a place_id

Give each of them a stable id instead of a slug:

```python
import uuid
it["legacy_item_id"] = it.get("item_id")   # keep the old one, to follow it later
it["item_id"] = f"venue_{uuid.uuid4().hex}"
```

Then fold rows with the same exact normalized name where none has a `place_id`, merge their `locations`, and point their signals and any outside references at the new id.

**Order matters.** Build the fold map from `legacy_item_id`. After the first step `item_id` is already the new one.

## Two mistakes to avoid

1. **Replacing an apostrophe with a space.** `re.sub(r"[^a-z0-9 ]", " ", name)` turns `robin's` into `robin s`, which never matches the bank's `Robins Fakeville`. Delete punctuation instead: `robin's` becomes `robins`.
2. **Looking only at `venue_name`.** Some items carry their name only in `name`. Index both.

Either one makes a second item for a place you already have, often under a wrong name that the lookup returned.

## Rules

- **Delete punctuation, don't space it:** `re.sub(r"[^a-z0-9 ]", "", name)`.
- **Index both `name` and `venue_name`.**
- **Match on `place_id` first**, then on the exact normalized name.
- **Never overwrite an existing `name`.** A lookup for a cut-off name can return a neighbor. Fill only what is missing: address, rating, price, cuisine, neighborhood, `place_id`, city.
- **The bank's city wins.** Use the city from Styx. Ask the lookup only for attributes, never for the city.
- **Signals are safe to repeat.** With `styx:{merchant}:{date}` as the key, a second run adds nothing.

## Snippet

```python
import re

def norm_tokens(name, cities=()):
    n = re.sub(r"[^a-z0-9 ]", "", (name or "").lower())   # delete punctuation, never space it
    drop = {"restaurant", "bar", "cafe", "llc", "inc", "general", "store", "deli", "pizza", "coffee"}
    drop |= {w for c in cities for w in c.lower().split()}   # strip_cities in config.json
    return {t for t in n.split() if t not in drop}
```

## Checks after any feed

- `items.jsonl` grew by exactly the number of new places. Known places are updated, not created.
- No two items share a `venue_name` in one city.
- Every new item has `enriched: true` and a `place_id`.
- The number of new signals is the number of new transactions.
