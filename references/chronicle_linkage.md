# Linking Taste places to Chronicle

Optional. Taste works without Chronicle.

**To let Chronicle search your places, you don't need this file.** Name `scripts/taste_connector.py` as a connector in Chronicle. It only reads, and copies nothing. See Chronicle's `docs/connectors.md`.

With the four files described at the end of `references/schemas.md`, it also brings preferences, brands, purchases and visits. To give an agent only a part, name the connector twice in Chronicle, each time with other `types`, such as `["place"]` and `["visit"]`, and let the agent read one of the two.

Use this recipe only when the user asks for Taste places to be stored in Chronicle as entities, linked both ways. It writes to Chronicle's database, so say that first and take a backup.

## Scope

Link the places the user asked about and nothing else. If other stores, such as people in Weave, look incomplete along the way, mention it. Don't change them.

## Who can read the links

Where someone eats and stays is private, even though the places themselves are public. Create every entity and fact here with `read_acl: "owner_only"`, owned by the user's own agent. Give another agent access only when the user names it.

## Match, create, link

For each Taste item that is a restaurant, hotel or other venue:

1. It needs a `place_id`. If it has none, enrich it first.
2. `nnm = re.sub(r'[^a-z0-9]+', '_', (normalized_name or venue_name or name).lower()).strip('_')`.
3. If `nnm` matches a Chronicle `Place` that has no Taste link yet, link to it. Otherwise create one with `belief_id = f"taste_{item_id}"`.
4. On the Chronicle entity set `external_provider="taste"` and `external_ref=item_id`.
5. Write a fact with `predicate_canonical="google_place_id"` and the `place_id` as its body.
6. Add `chronicle_id` to the Taste item and rewrite `items.jsonl`.

Dedup by `place_id`, so that several Taste items for one venue don't make several entities.

## Engine calls

- **Load:** put the Chronicle plugin folder on `sys.path`, then `from engine.store import MemoryStore` and `from engine.reducer import Reducer`. `store = MemoryStore(db_path)`, `store.reducer = Reducer(store, embedder=None)`.
- **`upsert_belief` is on the store**, not on `Reducer`.
- **`entities` has no `status` column.** Facts do.
- **Link an existing entity:** `store.update_belief("entities", belief_id, external_provider="taste", external_ref=item_id)`.
- **Create one:**
  ```python
  store.upsert_belief("entities", {
      "belief_id": f"taste_{item_id}", "type": "Place", "name": name, "normalized_name": nnm,
      "aliases": "[]", "domain": "user", "owner": owner, "read_acl": "owner_only",
      "external_ref": item_id, "external_provider": "taste",
      "fact_count": 0, "relationship_count": 0, "created_at": now, "last_seen_at": now})
  ```
  A row with the same name, type, owner and domain is matched, not duplicated.
- **Make the fact repeatable** with `qualifiers_hash({"source": "taste"})`.
- **Merge a duplicate:** `store.update_belief("entities", belief_id, merged_into=canonical_belief_id)`.

## Back up first

Chronicle's database runs in WAL mode, so recent writes sit in a second file. Copying only `chronicle.db` while it is in use can give a broken copy. Use SQLite's own backup, which is safe on a live database:

```bash
sqlite3 chronicle.db ".backup 'chronicle-before-taste.db'"
sqlite3 chronicle-before-taste.db "PRAGMA integrity_check;"
```

Go on only when the check prints `ok`.

## Check

- Every Chronicle `Place` with `external_provider='taste'` points at an `item_id` that exists in `items.jsonl`.
- Every Taste item with a `chronicle_id` points at a `Place` that exists. Several items can share one.
- All of them have `read_acl` `owner_only`.

Chains with many branches: see `references/multilocation_merge.md`.
