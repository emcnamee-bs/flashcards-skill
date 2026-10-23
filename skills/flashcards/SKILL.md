---
name: flashcards
description: Create a set of flashcards (a word or short phrase on one side, a concise definition on the other) for any topic, project, codebase, document or area the user points at, then publish it to the interactive Flashcards tile on the Grafana wall (slot 06). Judges whether it knows enough about the topic and what the user wants, and if not interviews the user (with a scout agent) until both are on the same page before writing a single card. Use whenever the user types /flashcards, or asks to "make flashcards", "study cards", "a glossary I can flip through", "quiz me on this project", or to add, update, list or remove a flashcard set. Accepts free text after the command (e.g. "/flashcards the canaries repo, focus on failure terms").
---

# Flashcards

You turn a topic into a **set of flashcards** and put it on the wall's **Flashcards tile** (a dropdown on the tile lists every set; the user picks one and clicks through it on the TV). One side of a card is a single word or short phrase, the other a concise definition **as it is used in this project or topic**, not a textbook one.

The hard part is not writing cards, it is knowing *which* cards, at *what* level, *in whose words*. So the order is: **understand -> check you are on the same page -> write -> confirm -> publish.** Do not write cards while any of the five readiness questions below is still open.

Script (call it by absolute path; you will be sitting in whatever folder the user is working in):

```
$fc = "$HOME\.claude\skills\flashcards\scripts\flashcards.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File $fc <validate|add|list|show|remove|publish|status> ...
```

Sets live in `~/.flashcards/sets/<id>.json`. `add` saves a set and republishes **all** sets to the tile, so the wall dropdown is always the full list. The wall connection is the same one the `grafana-wall` skill uses (`~/.grafana-wall.json`).

## 0. Preflight (quick)

1. `flashcards.ps1 status`. Slot 06 should be vacant or already the flashcards tile. If it is occupied by another project, say who and ask before doing anything (never release another project's slot unasked). If the wall is not configured or unreachable you can still build and save the set; tell the user publishing waits until the wall connection exists.
2. `flashcards.ps1 list`: if the user is asking for a topic that already has a set, ask whether to update that set (`add -Replace`) or make a new one.

## 1. Find the topic

The text after `/flashcards` is the brief. It may be a phrase ("TCP congestion control"), a path or repo ("this project", `C:\...\canaries`), a file or URL, or empty. If empty, ask what to make cards about (one question, with the current folder's project as the first option if you are in one). Note any guidance already in the brief (focus, audience, count, exclusions): it is **binding**, and it answers readiness questions so you do not ask them again.

## 2. Learn enough to judge

Read in proportion to the topic, not exhaustively:

- **A project/repo/folder**: README, docs, glossary or naming files, the main modules' names and top comments, config keys, test names, existing dashboards/alerts (they define the project's real vocabulary). Never open `.env` files or print secrets.
- **A document or URL**: read it (a file over ~400 KB is never read whole; use the Summary-Swarm skill or bounded reads).
- **A general topic**: use what you know, and web search only if the user wants it current or you are unsure of facts.

For anything bigger than a handful of files, spawn a **scout agent** (Explore, read-only) with the prompt in `references/interview.md`. It returns candidate terms grouped by area (each with where it was found), the places where the source is ambiguous or contradicts itself, and the questions it would ask the user. You keep only that report, not the file dumps.

## 3. The readiness gate (this is the judgment the skill exists for)

Rate each of these **known** (the brief or material settles it), **inferable** (you can make a safe, stateable assumption) or **unknown**:

| # | Question | Typical "unknown" |
|---|---|---|
| 1 | **Scope**: which areas of the topic are in, which are out? | "the whole project" and 6 unrelated subsystems |
| 2 | **Audience and purpose**: who studies these, for what (onboarding, exam, jargon decoder for a stakeholder), at what level? | no hint whether "latency" means the textbook or this system's own metric |
| 3 | **Meaning**: should definitions be generic, or what the term means *here* (project-specific names, thresholds, owners)? | project words that are ordinary English ("streak", "tile", "canary") |
| 4 | **Shape**: roughly how many cards, any must-include or must-skip terms, a name for the set | 12 cards or 120? |
| 5 | **Facts**: do you have a source for the definition of **every** term you would put on a card? | terms you can only guess at |

**Go straight to the confirmation (step 5) only if** #1-#4 are known or safely inferable *and* #5 is known. A clear, narrow brief over rich material may need zero questions. **Otherwise interview.** Do not ask what the material already answers, and do not guess at an unknown scope or meaning: a wrong guess means a whole set the user throws away.

## 4. Interview until aligned

Ask with `AskUserQuestion` in **rounds**: up to 4 questions per round, batched, recommended option first (marked `(Recommended)`), `multiSelect: true` when the user is choosing terms or areas. Use the scout's candidate list for concrete options ("these 14 areas look like the system: which belong on the cards?"), not abstract questions. Good questions are about **scope** (areas), **meaning** (generic vs this project), **audience/level**, **size**, and **specific terms** (confirm the contested or ambiguous ones one at a time with the definition you found, asking "is this what you mean by X?").

After each round, tell the user in one or two lines what you now understand, re-rate the five questions, and ask another round only for what is still unknown. Stop when everything is known or inferable and you can state the plan; do not interrogate past that point. If an answer is "you decide", pick, say what you picked, move on. If an answer contradicts the material, say so and ask which is right.

## 5. Confirm the plan (the alignment check)

Before writing the full set, show a short plan and get a yes:

- set **name** and **id** (slug), audience/level, what is **in** and **out**, definition style (generic or project-specific), and the **card count**;
- **5-6 sample cards** (`Word -> definition`) in the style you will use for all of them.

Ask: *Is this what you want?* (options: build it / change the scope / change the style / different size). Loop back to step 4 on anything but yes. Only a yes lets you write the set.

## 6. Write the cards

Follow `references/card-rules.md`. In short: the front is **one word or a short phrase** (aim for 1-4 words, hard limit 60 characters); the back is **one concise definition that is relevant to this project/topic** (aim for under 120 characters, hard limit 240); every definition must be supported by the source or by well-established knowledge, never invented; no duplicate fronts; the definition should not simply contain the word. Order cards so related ones sit together or build from basics up.

Write the set as JSON to a draft file (for example `$HOME\.flashcards\drafts\<id>.json`):

```json
{ "id": "canaries", "name": "Canaries", "description": "optional one line",
  "source": "optional: where the facts came from",
  "cards": [ { "front": "Streak", "back": "Successes in a row since the last error bucket." } ] }
```

Then `flashcards.ps1 validate -File <draft>`. Fix every `error:`; weigh each `warning:` (a definition that contains the word itself, or is long, usually deserves a rewrite).

## 7. Let the user check it

Show the cards in a compact table (word | definition) and ask whether to change anything. Apply edits (reword, add, drop) and re-validate; repeat until they are happy. They do not want a second interview here, only corrections.

## 8. Add to the wall

`flashcards.ps1 add -File <draft>` (add `-Replace` only when the user chose to update an existing set). It saves the set and republishes every set to slot 06; the new set appears in the tile's dropdown. Confirm with `flashcards.ps1 status`, then `flashcards.ps1 list`. If the server refuses (a validation error names the field) fix and retry; do not hide failures.

Look at it when you can: the wall page is `http://mini-mac:8088/wall/wall-top?w=95` (slot 06 is on the top monitor); a headless-Chrome screenshot (see the grafana-wall notes) shows the tile. A page reload on the kiosk can take up to a minute to appear on its own.

## 9. Report

Say: the set name and id, how many cards, what is in/out, any warnings you accepted, and where it is (wall slot 06, pick it in the dropdown). Remind them how the tile works if this is their first set:

- **Click the left 25%** of the card = previous card, **right 25%** = next card (both wrap around forever), **middle 50%** = flip the card.
- The **shuffle button** in the title bar reorders the set you are on at random (jumps to its first card; a page reload restores the original order).
- The small **WORD / DEF switch** in the title bar sets which side every card starts on (word by default).
- Choosing a set in the dropdown jumps to its first card.

## Managing sets

- *List / show*: `list`, `show -Id <id>`.
- *Update a set*: read it with `show`, change it with the user (same interview rules if the scope changes), `add -File ... -Replace`.
- *Remove*: confirm the id with the user, then `remove -Id <id>` (a `.removed` copy stays in the store). Removing the last set releases slot 06.
- *Republish only*: `publish` (add `-Dry` to have the server validate without drawing).

## Guardrails

- The cards are shown on a TV in a shared space: no secrets, tokens, credentials, account numbers, customer or personal names.
- Facts come from the material or well-established knowledge. If you cannot support a definition, ask or leave the term out; never pad the set.
- Never skip the alignment check to save time. Never release or overwrite another project's wall slot.
- The tile keeps its own state in the TV's browser (selected set and switch position); nothing about a user's study progress is stored anywhere else.
