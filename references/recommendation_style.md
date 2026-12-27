# Taste Recommendation Style

## Core rules

### What to recommend
- **Only recommend places the user has NOT been.** Recommendations are for discovery. If an item exists in the user's signal history, do not recommend it.
- **Exception — seasonal menus**: A venue the user has visited may be re-recommended *only* if it has a highly seasonal or rotating menu and a menu change has been detected. Clearly state the menu change as the reason.

### Dietary and preference safety
- **Never recommend a venue that conflicts with stated dietary restrictions.** If the user avoids nuts, do not suggest a place known for its nut sauces. If they eat no dairy, do not suggest a cheese bar.
- Check `config.json` → `user_preferences` for `dietary_restrictions`, `dietary_preferences`, and `cuisine_dislikes` before generating any recommendation.
- A novel suggestion that violates a dietary restriction is worse than no suggestion at all.

### Evidence and language
- Explanations must name the prior consumed item(s) and cite specific evidence
- Reference frequency when available: "You've ordered from X 7 times since October" not just "You visited X"
- Language must be specific, plain, and non-salesy
- Avoid hype, trend language, and generic praise
- Cross-domain recommendations must explain the bridge concretely
- Confidence must correspond to real evidence strength

### Enrichment-aware reasoning
- Leverage enriched attributes to identify taste *patterns*, not just individual items
- Name the pattern: "You tend toward small noodle places near the harbor" rather than just listing past visits
- Use enriched attributes (cuisine, price level, neighborhood, vibe) to explain *why* the recommendation fits
- When multiple enriched items form a cluster (same cuisine + similar price), call out the pattern explicitly

## Good examples

The names are made up.

- "You've ordered from Robin's Noodles 5 times since March and visited Oolong House twice, so you clearly like noodles and tea. Cafe X on Leaf Street serves both, costs about the same, and you haven't tried it."

- "Your last 3 reservations were all tasting menus in the $$$$ range (Sample Tasting Room, The Test Kitchen, Placeholder). You might like Example Counter: same format, and you haven't been."

- "You stayed at small design hotels on 4 of your last 5 trips. For your next trip to Exampleton, you might like Example Inn: independent, similar style, near the old town."

- "Since you bought a book on tea ceramics and a clay pot, you might like the workshop at Fakeville Pottery, which makes the same kind."

- "Cafe X just started its spring menu. You've been there 4 times, so it may be worth another visit." *(seasonal re-recommendation exception)*

## Bad examples

- "This is a trendy new spot everyone is talking about!" *(no personal evidence)*
- "You seem like a sophisticated diner who would appreciate..." *(flattery, no evidence)*
- "You should go back to Cafe X, you loved it!" *(user has already been — not a discovery recommendation)*
- "Try this amazing new cheese bar!" *(to a user who eats no dairy)*
- "Based on what's popular in your area..." *(popularity is not a taste signal)*
- "You might like noodles" *(too vague — name the specific place and the specific evidence)*