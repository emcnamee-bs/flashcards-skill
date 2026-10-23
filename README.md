# flashcards-skill

`/flashcards` is a Claude Code skill that makes **flashcards for whatever topic you point it at**, and puts them on an **interactive Flashcards tile** on the Grafana wall (slot 06), where you pick a set from a dropdown and click through the cards on the TV.

- **A card**: one side is a single word or short phrase, the other is a concise definition *as it is used in this project*.
- **The skill judges what it knows.** It reads the project or topic (with a scout agent for anything big) and rates five things: scope, audience/purpose, meaning (generic vs project-specific), size and shape, and whether it has a source for every definition. If any is unknown it **interviews you in rounds** until you and the agent are on the same page, then shows a plan with sample cards and waits for your yes before writing the set.
- **The tile** (80% card, 20% title bar with the set dropdown, a shuffle button and a Word/Def switch):
  - click the **left 25%** of the card = previous, **right 25%** = next (both wrap around forever), **middle 50%** = flip;
  - the small **WORD / DEF** slider picks which side every card starts on (word by default, applied to each new card and when you switch sets);
  - the **shuffle** button reorders the current set at random and jumps to its first card (lit while shuffled; click again to reshuffle; a page reload restores the original order);
  - choosing a set in the dropdown shows its first card immediately;
  - every set `/flashcards` creates is added to the dropdown automatically.

## Use

```
/flashcards the canaries repo, focus on failure terms
/flashcards                  (it asks what the cards are about)
```

Sets are stored as `~/.flashcards/sets/<id>.json`; the CLI the skill uses also works by hand:

```
powershell -NoProfile -ExecutionPolicy Bypass -File %USERPROFILE%\.claude\skills\flashcards\scripts\flashcards.ps1 list
... validate -File set.json | add -File set.json [-Replace] | show -Id x | remove -Id x | publish [-Dry] | status
```

## Install (Windows, PowerShell 5.1+)

1. `powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1` copies the skill to `~/.claude/skills/flashcards`.
2. One-time wall-server step: apply `server/slot-writer.patch` and `server/flashcards.js` to the slot-writer on mini-mac. See [`server/DEPLOY.md`](server/DEPLOY.md). (Done on 2026-10-23.)
3. The wall connection is the one the `grafana-wall` skill uses (`~/.grafana-wall.json` or `WALL_URL`/`WALL_KEY`).

`examples/flashcards-demo.json` is a starter set that explains the tile's controls; `flashcards.ps1 add -File examples\flashcards-demo.json` puts the tile on the wall, `remove -Id flashcards-demo` takes the set off again.

## Layout

| Path | What |
|---|---|
| `skills/flashcards/SKILL.md` | The skill: understand -> readiness gate -> interview -> alignment check -> write -> validate -> confirm -> publish |
| `skills/flashcards/references/` | `interview.md` (scout prompt, round discipline), `card-rules.md` (what a good card is) |
| `skills/flashcards/scripts/flashcards.ps1` | validate / add / list / show / remove / publish / status |
| `server/flashcards.js` | the tile's in-page script (dropdown, switch, click zones, animation) |
| `server/slot-writer.patch`, `server/DEPLOY.md` | the additive change to the wall's slot-writer and how to deploy it |
| `tests/` | server tests, headless-browser tests (106 checks at 3 panel sizes), a live click test against the real wall, CLI tests |

## Design notes

- **Limits are refused, never cut**: a front over 60 characters or a back over 240 is an error (client and server), because silently clipping a definition teaches the wrong thing. 30 sets, 300 cards per set, 120 KB per tile.
- **State**: the card position lives in the page; only the selected set and the switch position are kept (browser `localStorage`), so a reload starts again at card 1 of the same set.
- **Safe on a shared screen**: the script builds the card with `textContent`, never `innerHTML`; the server HTML-escapes the payload; the skill refuses secrets and personal names on cards.
- The flashcards project is **not** registered with the wall's auto-refresh (it has no live data), so nothing redraws or overwrites it; only `flashcards.ps1 publish`/`add`/`remove` do.
