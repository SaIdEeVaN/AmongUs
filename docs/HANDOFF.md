# Handoff, 22 December 2026

What is still open. Delete this file when the list is empty. The `handoff/*` branches are kept; the pieces marked done here are merged.

**Done on `main`:** rules and leak fixes, portal fixes, docs, CI and organizer-tool fixes, and audit findings 1 to 12.

## Left to do

1. **Cascade ports.** Cascade is on `main` for Python teams; teams in Java, C++ and C are skipped. Porting the two pairs is the owner's choice.
2. **TypeScript prototype** (`handoff/prototype-frontend`, `handoff/prototype-backend`): run its own build and tests, check that it makes no outside
   request. It stays separate and unwired. Leave the `shyam` branch alone.
3. **Smaller findings, not started:** the tamper scan misses some cases; one laptop can queue any number of uploads and Reactor checks;
   `recover` accepts some damaged backups; a language switch can race a save.
4. **Audits that never reported:** API security and storage; the Mission console.

## Owner decisions already made

- Scores stay hidden on the board and projector until the finale.
- Fix the prototype but keep it separate.
