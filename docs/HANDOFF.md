# Handoff, 22 December 2026

What is still open. Delete this file when the list is empty. The `handoff/*` branches are kept; the pieces marked done here are merged.

**Done on `main`:** rules and leak fixes, portal fixes, docs, CI and organizer-tool fixes, and audit findings 1 to 12, the smaller findings, Cascade for
Python teams, and the TypeScript prototype fixes.

## Left to do

1. **Cascade ports.** Cascade is on `main` for Python teams; teams in Java, C++ and C are skipped. Porting the two pairs is the owner's choice.
2. **Two audits never ran to the end:** API security and storage; the Mission console.
3. **Prototype API against a real PostgreSQL:** three tests skip without `TEST_DATABASE_URL`.

## Owner decisions already made

- Scores stay hidden on the board and projector until the finale.
- The TypeScript prototype is fixed but stays separate and unwired. Leave the `shyam` branch alone.
