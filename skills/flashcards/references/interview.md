# Scout agent and interview notes

## Scout prompt (give this to an Explore agent; fill in the bracketed parts)

> You are surveying **[topic / project path / document]** so a flashcard author can decide what cards to make. Read-only: do not edit anything, never open `.env` files, never print secrets, never read a file over ~400 KB whole.
>
> The cards will be: a single word or short phrase on one side, a concise definition **relevant to this project** on the other. The brief from the user so far: **[verbatim brief, or "none"]**.
>
> Return, tersely (no file dumps):
> 1. **Areas**: 4-12 areas/subsystems/themes of the topic, each with one line on what it is and 3-6 representative terms.
> 2. **Candidate terms**: up to 80 terms worth a card, grouped by area, each with `where it is defined or used` (file:line, section or URL) and a confidence: `defined` (the source defines it), `used` (only used, meaning inferred), `unclear`.
> 3. **Project-specific meanings**: ordinary words this source uses in a special way (e.g. "tile", "streak", "canary") and what they mean *here*.
> 4. **Ambiguities and conflicts**: terms defined two ways, undefined jargon, stale docs that disagree with the code.
> 5. **Questions you would ask the user** to decide scope, audience, level and size (max 8, most important first), each with 2-4 concrete options drawn from what you found.
> 6. **Size of the source** and anything you could not read or reach.

## Turning the report into questions

- Scope question: the areas as a `multiSelect` (up to 4 options per question; if there are more areas, group them or ask in two questions; "Other" is always available).
- Meaning question: "generic definition" vs "what it means in this project" vs "both on one card (generic, then how this project uses it)".
- Audience question: new teammate / experienced teammate / non-technical stakeholder / exam-style recall.
- Size question: a sensible number from the candidate count (e.g. "core 15", "standard 30", "everything ~60").
- Term-level questions only for `unclear`/conflicting terms the user cares about; show your best-found definition and ask whether it is right.

## Round discipline

- Batch questions; at most 4 per round; put your recommendation first.
- After each round, say in one or two lines what is now settled, then re-rate the five readiness questions in SKILL.md. Another round only for what is still `unknown`.
- Stop interviewing once you can state the plan with samples; the alignment check (SKILL.md step 5) is the exit.
- If the user answers "you decide", decide, say what you decided, and move on. If their answer contradicts the source, say so and ask which wins.
- A request that already names scope, level, size and meaning needs no interview: go to the alignment check.
