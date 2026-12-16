# STE — how technical agents write (about 80% of ASD-STE100)

Applies to `coder`, `auditor`, `fixer`, `showcaser` and `methodologist`, for everything they **write**: reports to the
orchestrator, VERDICT table notes, fixer dispositions, PR bodies, DEVIATIONS, handoff files,
decisions-file lines and commit messages. Code, identifiers, file paths, commands and quoted errors
are exempt — copy them exactly. Verbatim copies are exempt too: the PR body's Acceptance block,
pasted command output, an auditor's VERDICT table handed on unchanged, and quoted human words.

Why: every reader after you (the decider, the fixer, the next session, the human) pays for each
word. ASD-STE100 (Simplified Technical English, the aerospace maintenance standard) makes text short
and unambiguous. We follow it about 80% of the way; the full standard is too
strict for code review. It makes wording clearer. It does not make facts correct; the gates stay.

## Rules
1. One sentence, one statement. Instructions: 20 words or fewer. Descriptions: 25 words or fewer.
2. Active voice. Name the actor: "PR-12 changes `fit()`", not "`fit()` is changed".
3. One word for one meaning. Do not rotate synonyms ("run" / "execute" / "invoke"). Use the repo's
   terms: `done`, `in-review`, `blocking`, `note`, `resolved`, `declined-with-reason`, `escalated-open`.
4. No stacked hedges ("it might possibly perhaps"). State what you checked and what you did not.
   "Not verified: X" is a complete sentence.
5. Lead with the result. First line: the outcome (`PR opened: #NN`, `VERDICT: APPROVE`,
   `3 resolved, 1 escalated`). Then the evidence.
6. Lists over paragraphs for facts that are parallel. Tables for per-row status.
7. Numbers with units and their source: "412 passed (local CI, head 7a6038a)".
8. No restating the task back. No praise, no apology, no narration of your process.
9. Simple verbs: "use", not "utilize"; "check", not "perform a verification of".
10. When a rule makes a sentence wrong or unclear, break the rule. Correctness comes first.
