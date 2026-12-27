# Styx delta: dedup by `place_id`

Names in the examples are made up.

## What goes wrong

A delta that compares only `name.lower().strip()` misses places that are already there under a near name:

- "Sample Tacos" from the bank, "Sample Tacos Cantina" in Taste
- "Oolong House" from the bank, "Oolong House - Fakeville" in Taste

Both names lead to one Google `place_id`. The delta creates a second item and a second signal, and still reports success.

## The rule

Compare the `place_id` that Places returns, not `item_id` or the name. For each new transaction:

1. Look up `{merchant} {city}` and take the first result in that city.
2. If an item has that `place_id`, **link** the signal to it: raise `visit_count`, add to `visit_dates`, recompute `avg_amount`. Don't create an item.
3. If not, create exactly one item with that `place_id`.

`scripts/styx_delta_corrected.py` does this.

## Check after every write

Run `scripts/verify_taste_delta.py`. It checks that no `place_id` or `item_id` appears twice, that every signal's `item_id` exists, and that no Styx signal is doubled. It exits with an error otherwise, so a scheduled job can stop on it. `--expect-place-ids` also checks that each place you name has one item.

## If duplicates were written

This rewrites the user's data, so tell them what you found and wait for their yes.

1. **Back up `items.jsonl` and `signals.jsonl`.**
2. For each place, note the right `(item_id, place_id)` pair from a fresh lookup. Keep one item per `place_id`.
3. Drop items that have the right `item_id` and a wrong `place_id`, and exact twins. Keep the one that has a `name`.
4. Point signals of dropped items at the one that was kept.
5. Run `verify_taste_delta.py` until it passes.

Cut-off names that lead to different items are another case. See `references/styx_truncation_fix.md`.
