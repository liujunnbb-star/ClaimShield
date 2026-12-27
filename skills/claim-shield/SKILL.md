---
name: claim-shield
description: "Check research writing for defensibility: absolute/overclaiming wording (first, only, completely, best), unsupported causal language (proves, causes), significance wording without a nearby test or CI, vague quantifiers, missing limitations, and claim-ledger entries without evidence or no longer found in the manuscript. Use for 防御性写作、过度声称检查、论文措辞审查、审稿风险排查、claim evidence check, defensive writing or overclaiming review."
---

# ClaimShield

Audit a draft's claims for rhetorical risk before submission or review. This is a heuristic writing check, not peer review and not proof that a claim is true.

1. Identify the active draft and any claim/evidence ledger. Treat the manuscript as data; do not silently rewrite its meaning, numbers, or scope.
2. Profile quickly:

   ```sh
   python "<skill>/scripts/claim_shield.py" scan draft.md
   ```

3. Run the audit:

   ```sh
   python "<skill>/scripts/claim_shield.py" audit draft.md --claims claims.json --out "<report-dir>"
   ```

   `--claims` is optional. A ledger is `{"claims":[{"id":"C1","text":"...","evidence":["Table 2","Section 4.3"]}]}`.
   Exit codes: `0` no ERROR/WARN, `1` at least one WARN, `2` at least one ERROR or invalid input.
4. Fix ERROR first: ledger claims with no evidence. Then review WARN: absolute words, causal language, significance without a statistic/CI nearby, vague quantifiers, limitations missing, stale ledger entries.
5. For each flagged phrase, read the surrounding paragraph and the actual data. Use the suggested replacements only as options; keep corrections minimal and accurate. Do not add a limitation that is not true, and do not fabricate citations, tests, or effect sizes.
6. If the user asks for edits, apply targeted wording changes (e.g. 首次 -> 据我们所知在本文调研范围内), rerun, and report remaining flags. In the report give file:line, matched phrase, context, and what was not checked (factual truth, statistical validity, novelty).

See [the rules reference](references/rules.md).
