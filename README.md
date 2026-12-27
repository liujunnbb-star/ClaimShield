# ClaimShield

**Would a strict reviewer call this sentence an overclaim?**

ClaimShield is an agent skill and offline Python checker for defensive research writing. It flags absolute/overclaiming words, unsupported causal wording, `显著`/`significantly` without a nearby statistic or CI, vague quantifiers, missing limitations, and claim-ledger entries with no evidence or that no longer appear in the manuscript.

## Try it locally

Run from the repository root with Python 3.9+. Only the standard library is required.

```sh
python skills/claim-shield/scripts/claim_shield.py scan demo/draft.md
python skills/claim-shield/scripts/claim_shield.py audit demo/draft.md --claims demo/claims.json --out demo/preview
```

Open `demo/preview/report.html`. The synthetic demo deliberately contains absolute words, causal wording, significance without stats, a vague quantifier, a claim without evidence, and a claim not found in the draft. The audit reports **1 ERROR, 7 WARN, 0 INFO** and exits with code 2.

## What it checks

| Severity | Checks |
|---|---|
| ERROR | ledger claim without evidence, empty claim |
| WARN | absolute/overclaiming wording, causal wording, significance without nearby p-value/CI, vague quantifiers, missing limitations, stale ledger claim |

See [the rules reference](skills/claim-shield/references/rules.md).

## Use with an agent

Copy the whole `skills/claim-shield` directory into the agent's skill directory (`$CODEX_HOME/skills`, `~/.codex/skills`, or `.claude/skills`). Start a new session and try:

> Use $claim-shield to audit my draft for overclaiming and unsupported causal or significance wording. Give me file:line, context, and minimal rewrites that keep my numbers and meaning.

## Scope and limitations

- Offline, Python standard library only, no network.
- Heuristic phrase checks only; not peer review and not proof that a claim is true.
- Suggestions are options, not mandatory substitutions; preserve scope and numbers.
- Reports contain manuscript text; keep private drafts local.

## License

MIT. The demo is synthetic and contains no private data.
