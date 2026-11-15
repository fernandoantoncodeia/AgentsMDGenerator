---
title: Bug Fix Validation Review
trigger: openspec/ directory exists at the repo root
---
- For a bug/crash-fix OpenSpec change, review the fix against the real evidence once tasks.md is complete — before apply starts, not before archive.
- The depth follows the change's impact, not its size: no structural signal means a self-review in the delivery session; a structural change gets an independent reviewer.
- Structural signals: a new capability, a removed or renamed requirement, an architecture diagram change, a declared `structural: yes`, a core hazard file.
- Where a workflow harness sets the review level, follow it and never choose it yourself; never open a separate agent session for a self-review.
- An independent reviewer is tool-restricted per Subagent Containment, never a context-inheriting fork.
- Whatever the level, check against real evidence (crash reports, logs, tickets), not the design's own narrative.
- Score exactly four things: does it solve the reported problem, any collateral regressions, similar unaddressed occurrences elsewhere, and is the fix provable.
- Apply may not start while a finding is open; fix and re-review, or have a human explicitly waive it with a reason — never self-waive.
- Re-run the review once more after implementation, before archive, as a regression check against what was actually built.
