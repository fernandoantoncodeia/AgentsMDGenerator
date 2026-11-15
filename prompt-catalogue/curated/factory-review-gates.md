---
title: Factory Review Gates
trigger: project has .persona-factory
---
- Bug Fix Validation Review: for a bug/crash-fix OpenSpec change, review the fix against real evidence once tasks.md is complete — before apply starts, not before archive.
- The harness sets each review's level from the change's impact; do not choose it yourself.
- Score exactly four things: solves the reported problem, any collateral regressions, similar unaddressed occurrences elsewhere, is the fix provable.
- Apply may not start while a finding is open; fix and re-review, or have a human explicitly waive it with a reason — never self-waive.
- Re-run the review once more after implementation, before archive, as a regression check against what was actually built.
- Levels: 0 not applicable, 1 self-review in the delivery session, 2 independent reviewer, 3 panel. Never derived from diff size.
- Structural signals: a new capability, a removed or renamed requirement, an architecture diagram change, a declared `structural: yes`, a hit on a core hazard file.
- Reserve independent and panel reviews for structural changes; with no structural signal, self-review in the session and open no separate agent session.
- An independent reviewer is tool-restricted per Subagent Containment — never a context-inheriting fork, never full-access.
- Hazard Guardrail Review: keep a curated hazard file list per domain (e.g. concurrency-reentrancy, security-sensitive-surface), each entry marked core or ordinary; unmarked counts as core.
- A diff touching an ordinary listed file gets a self-review; a core listed file gets an independent review focused on that hazard.
- Keep each list current: add a file the moment a new hazard shape is found. Re-marking core to ordinary during a change lowers nothing; the base commit's mark counts.
- The harness, never the model, writes the review record. Only critical findings block and loop; every other finding goes to the review backlog in the round it is reported.
- Never let an open critical finding ship silently or be self-waived; a waiver is a recorded human decision with a reason.
- Run hazard review before the change is done, even when it is not a bug fix, once per round the harness allows; do not start extra rounds by hand.
