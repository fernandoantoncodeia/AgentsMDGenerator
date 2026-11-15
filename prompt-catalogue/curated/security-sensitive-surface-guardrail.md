---
title: Security Sensitive Surface Guardrail
trigger: default-on
---
- Maintain an explicit list of security-sensitive files and functional areas, each marked core or ordinary; an unmarked entry counts as core.
- Core: a trust boundary or a secret. Ordinary: the rest of the list.
- Sensitive areas: auth/session gates, credential and secret storage, cryptography, data deletion, privacy consent, network trust boundaries.
- Any diff touching a listed file or area triggers a security review before the change ships.
- Depth follows the mark: an ordinary file gets a self-review in the delivery session; a core file or a structural change gets an independent reviewer.
- Where a workflow harness sets review levels, follow its level.
- An independent reviewer has no prior stake in the fix; every review checks real threats, not the author's own reasoning.
- Record the review's verdict explicitly; never let an open finding ship silently or be waived by the implementer.
- Keep the list current; treat a missing entry as a gap to close, not an oversight to ignore.
