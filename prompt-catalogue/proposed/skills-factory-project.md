---
title: Skills Factory Project
trigger: ''
---
- After `factory-workflow-v2 start`, watch the run with a background Monitor on `status`. A run waiting on a human makes no progress and sends no notice.
- On `waiting_human` or `waiting_approval`, show the user the open points and the exact command: `decide <id> <step> --decisions file.json --by <name>` or `approve <id> <step>`.
