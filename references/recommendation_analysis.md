# Recommendation Analysis Process

Step-by-step procedure for generating a recommendation from Taste data. This is the analytical backbone that feeds into `recommendation_style.md` for output formatting.

## Procedure

### 1. Load Data

Always load all three files from the data folder:
- `signals.jsonl` — all consumption signals
- `items.jsonl` — all item records with enrichment data
- `config.json` — strength model params + user preferences

### 2. Compute Effective Strengths Per Item

Use the strength model from `config.json`:

```python
from datetime import datetime, timezone
from collections import defaultdict

now = datetime.now(timezone.utc)
item_signals = defaultdict(list)
for s in signals:
    iid = s.get("item_id", "")
    if iid:
        item_signals[iid].append(s)

for iid, sigs in item_signals.items():
    strengths = []
    for s in sigs:
        stype = s.get("signal_type", s.get("source_type", "visit"))
        base = strength_cfg.get(f"base_{stype}", 0.6)
        ts_str = s.get("timestamp", s.get("created_at", ""))
        if ts_str:
            try:
                ts = datetime.fromisoformat(ts_str)
                days_since = (now - ts).days
            except:
                days_since = 365
        else:
            days_since = 365
        decayed = base * (0.5 ** (days_since / halflife))
        strengths.append((decayed, days_since))
    
    max_strength = max(s[0] for s in strengths)
    freq_bonus = min(freq_cap, freq_per_visit * (len(sigs) - 1))
    min_days = min(s[1] for s in strengths)
    recency_bonus = recency_value if min_days <= recency_days else 0
    effective = min(1.0, max_strength + freq_bonus + recency_bonus)
```

### 3. Build Visited Venue Set

Extract ALL venue names from items.jsonl. Normalize to lowercase for dedup:

```python
visited = set()
for it in items:
    vn = it.get("venue_name", "")
    if vn:
        visited.add(vn.lower().strip())
```

This is the blocklist — never recommend from this set.

### 4. Identify Taste Patterns

Focus on restaurant/food domain items with 2+ signals (repeat visits = pattern evidence):

- **Cuisine patterns**: Aggregate by cuisine tag, sort by total effective strength. Top 5 cuisines = taste profile.
- **Price comfort zone**: Distribution of `price_level` across top items. Look for where most of them cluster.
- **Frequency signals**: Items with 5+ signals are strong favorites. Reference them by name in the recommendation.
- **Cross-domain bridges**: If cuisine clusters overlap with price/spend patterns, note the intersection (e.g., "noodles at $" + "tea houses at $$$ for special occasions" → candidate is a noodle place with a tea menu).

### 5. Find Candidate Restaurants

Search the Michelin Guide, local food press or city guides for the top cuisine pattern(s), in the user's city or where they are going. Cross-reference every candidate against the visited set.

Use the agent's own web search and page reader. Search for the cuisine and the city, not for anything about the user.

### 6. Select and Format

Pick the candidate that:
- Matches the strongest cuisine pattern
- Fits the price comfort zone (or is a justified step up)
- Has strong external validation (Michelin, a well-known guide, 4.0+ rating)
- Is NOT in the visited set

Format per `recommendation_style.md`:
1. Restaurant name + location
2. Evidence paragraph: name specific prior venues, visit counts, spend data
3. Pattern statement ("You eat X regularly" / "You go to Y for elevated dinners")
4. What to order (from external reviews)
5. Confirmation it's new (not in signal history)
6. Caveats (price, format, etc.)

## Tips

- A refused approval is a stop. Scheduled runs use only the scripts that ship with this skill; if one isn't enough, write nothing, record `degraded: approval_required` and tell the user.
- `visited` set should include ALL items, not just enriched ones — calendar signals count too
- If a candidate's name partially matches a visited venue, flag for manual review rather than silently dropping
- Always check `config.json > user_preferences > dietary_restrictions` before finalizing
- When cross-referencing visited names, do fuzzy matching — the same restaurant may appear under slightly different names in items.jsonl vs. external sources
- Prefer news sites, guides and restaurants' own pages. If a site turns you away, use another source