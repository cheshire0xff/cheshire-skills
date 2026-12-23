---
description: Only the prompt for a character's portrait. He has no profile in the library yet.
tags: [answer]
plugins: ["../..", "../../../image-making"]
max_turns: 40
timeout_seconds: 600
allowed_tools:
  - Read
  - Glob
  - Grep
  - Skill
  - Write
  - Edit
  - "Bash(book-search:*)"
  - "Bash(book-library check:*)"
  - "Bash(book-library sidecar new:*)"
  - "Bash(book-library sidecar check:*)"
disallowed_tools: [Agent]
---

Write me a prompt for a portrait of Corwin Ashby from The Salt Lanterns. Call it corwin-portrait. Just the prompt for now; I'll make the picture another day.
