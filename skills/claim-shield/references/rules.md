# ClaimShield rules

Heuristic writing audit only. It flags phrases that reviewers often question; it
does not decide whether a claim is true, novel, or statistically valid.

## Text checks

| Code | Severity | What is flagged | Suggested direction |
|---|---|---|---|
| `ABSOLUTE_CLAIM` | WARN | 首次/首个/首创/唯一/完全/彻底/完美/绝对/100%/保证/确保/毫无疑问/显然/必然/总是/从不/最优/最佳/最好/最强/最快; first/only/unique/completely/perfect/guarantee/always/never/best/fastest | Qualify scope or state the condition (据我们所知，在本文调研范围内; under ... conditions) |
| `CAUSAL_CLAIM` | WARN | 证明/导致/使得; proves?/causes?/leads to | Use 表明/与……相关 unless a causal identification design or formal proof exists |
| `SIGNIFICANCE_NO_STAT` | WARN | 显著/significantly without a nearby p-value, p<..., CI, confidence interval, or α within ±150 characters | Add the test/CI/effect size, or use a descriptive word |
| `VAGUE_QUANTIFIER` | WARN | 大量/许多/很多/极大/非常/明显/a lot/many/various | Give a count, proportion, or citation |
| `MISSING_LIMITATIONS` | WARN | No 局限/限制/不足/未来工作/threat to validity/limitation/future work anywhere | Add an honest limitations paragraph |

English patterns use word boundaries, so `firstly` and `bestseller` are not flagged.
`约定`/`约束` are not treated as `约`.

## Claim ledger

`--claims claims.json` expects `{"claims":[{"id":"C1","text":"...","evidence":["Table 2"]}]}`.
`evidence` may be a list or a single string; empty evidence is an error.

| Code | Severity | Meaning |
|---|---|---|
| `CLAIM_NO_EVIDENCE` | ERROR | ledger claim has an empty evidence list |
| `CLAIM_EMPTY` | ERROR | ledger claim has no text |
| `CLAIM_NOT_FOUND` | WARN | normalized claim text is not found in the manuscript (stale ledger or reworded claim) |

Matching removes whitespace and common punctuation (Chinese/English) to tolerate
minor formatting differences. It does not verify that the cited evidence actually
supports the claim.

## Limitations

- Phrase lists are conservative and not exhaustive; context can make a flagged word fine.
- No semantic verification, no peer review, no statistical test, no novelty search.
- Suggestions are optional edits; changes must preserve the original meaning and numbers.
- Reports contain manuscript text and claim excerpts; keep private drafts local.
