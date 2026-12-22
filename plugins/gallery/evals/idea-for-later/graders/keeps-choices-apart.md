---
type: regex
target: {source: file, path: gallery/ashen-reach/kaela-thorn/pics/kaela-frozen-river-v01.prompt.md}
pattern: '## Idea(?:(?!\n## )[\s\S])*?\b(?:face|hair|braid\w*|brows?|eyes?|skin|jaw|nose|jerkin|tunic|gloves?|boots?|moon\w*|stars?|snow\w*|pose|mid-step|testing|view\w*|framing|framed|composition|full-length|close-up|foreground|style|painterly|painting|illustration)\b'
flags: i
match: not_contains
---

"Idea" holds what the user asked for and what the two descriptions say. None of these words is in either: they'd be Claude's own additions, which belong under "Creative choices".
