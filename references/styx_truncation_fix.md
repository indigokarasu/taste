# Cut-off merchant names that make duplicate items

Names in the examples are made up.

## Problem

Bank feeds cut merchant names at about 15 characters, in different ways. One restaurant can arrive as:

- `oolonghou`, `oolong house fa`, `oolong house` (Oolong House)
- `robinsnood`, `robin's noodles` (Robin's Noodles)
- `cafe x`, `cafe x is confirmed` (Cafe X, once from an email subject)

If each of them becomes an item, visits and strength are split between them.

## Cause

Comparing raw names. The variants only meet after a lookup, when they turn out to share a `place_id`.

## Rule

1. Look up all new names first.
2. Group the results by `place_id`, or by name and address when there is none.
3. Create one item per group, with the signals and spend of all its variants.
4. Set `item_id` on every signal. A signal that has only a raw `venue_name` can't be counted for its place.
5. Use a UUID for `item_id`, `signal_type: "purchase"` and `domain: "food"`.

`scripts/styx_delta_corrected.py` links by `place_id` and repairs unlinked Styx signals on each run. `taste_full_enrich.py` doesn't do this.

## Cleaning up old duplicates

No script here does it in one go. It rewrites the user's data, so tell them which places would be merged and wait for their yes. Then back up both files, merge each group into one item (counts, spend, visit dates), point the signals at it, and run `scripts/verify_taste_delta.py`.
