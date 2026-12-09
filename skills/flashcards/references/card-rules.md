# Card rules

A card has two sides, shown one at a time on a TV across a room.

## Front: the word

- One word or a short phrase. Aim for 1-4 words; the hard limit is 60 characters (the validator and the server both refuse more).
- The term as the project/topic actually spells it (`Streak`, `Update canary`, `slot-writer`). Do not decorate it (no numbering, no "What is ...?", no trailing punctuation).
- One concept per card. If a term has two project meanings, make two cards with the disambiguation in the front (`Tile (wall)` and `Tile (map)`), or one card whose definition says both only if they are tightly related.
- No duplicate fronts, even differing by case.
- Layout is the tile's job, never yours: do not shorten, hyphenate or insert line breaks to make a front fit. The tile wraps a phrase onto a second line at its spaces and shrinks a single long token (`serviceAccount.annotations`) until it fits, always inside the card and clear of the arrows (`tests/fit_check.py` proves it for every set).

## Back: the definition

- **Concise and relevant to this project or topic**: say what the term means *here*, not what a dictionary says. Include the number, threshold, owner or component name that makes it specific when the source gives one.
- One sentence by default; two short ones at most. Aim for under 120 characters, hard limit 240. It has to be readable at TV distance: the tile shrinks the type for long text, but short is better.
- Start with the thing, not with "It is" / "A term for". Do not repeat the front word inside the definition (the validator warns).
- Supported by the material or well-established knowledge. Never invent a number, owner, date or behaviour. If the source is ambiguous, ask the user or leave the card out.
- No secrets, tokens, credentials, customer or personal names, internal-only URLs. The wall is in a shared space.

## Set shape

- Name (max 40 chars) is what appears in the wall dropdown; the id is a lowercase slug (`a-z 0-9 _ -`, max 40).
- Sensible size: 10-40 cards for a focused set; split anything over ~100 by area into separate sets (30 sets max on the tile, 300 cards per set).
- Order: basics first, then terms that build on them; keep related terms adjacent.
- Style is uniform across the set (all definitions in the same voice and length band).

## Good and bad

| Front | Weak back | Better back (project-specific, concise) |
|---|---|---|
| Streak | A run of success. | Successes in a row since the last error bucket (14-day lookback). |
| Canary | A bird used in mines. | A scripted test player that exercises provisioning, update or content on a real device. |
| Slot | A place for something. | One of the 18 squares across the three wall monitors; one project per slot. |
| Hook | Something you hang things on. | The per-project script that queries live facts and prints the tile's JSON on each refresh. |

(Examples are from the grafana-wall/canaries projects; replace with the user's own material.)
