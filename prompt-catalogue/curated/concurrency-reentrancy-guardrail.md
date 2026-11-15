---
title: Concurrency Reentrancy Guardrail
trigger: project source contains async/await, actor, coroutine, or explicit lock/mutex/semaphore
  usage
---
- Maintain an explicit, curated list of files sensitive to reentrancy, each marked core or ordinary; an unmarked entry counts as core.
- Core: shared state or a serial context whose misuse hangs or corrupts. Ordinary: the rest of the list.
- Hazard shape: code that can re-enter a shared serial context (actor, lock, DB session, main queue) mid-transition and hang the app.
- Any diff touching a listed file needs a review focused on reentrancy, deadlock, and hang risk — not just an ordinary code review.
- Depth follows the mark: an ordinary file gets a self-review in the delivery session; a core file or a structural change gets an independent reviewer.
- Where a workflow harness sets review levels, follow its level; never open a separate agent session for an ordinary file.
- Keep the list current: add a file the moment a new hazard shape is found in production or testing; do not let it go stale.
- Run that review before considering the change done, even when it is not itself a bug fix.
