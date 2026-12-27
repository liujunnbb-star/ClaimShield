"""ClaimShield | defensive-writing audit for research claims.

Offline, Python 3.9+ standard library only. Flags overclaiming, unsupported
causal/statistical language, vague quantifiers, missing limitations, and
claim-ledger entries without evidence.
"""
import argparse
import json
import re
import sys
from html import escape
from pathlib import Path

SEV_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}
ABSOLUTE_RE = re.compile(
    r"首次|首个|首创|唯一|完全|彻底|完美|绝对|100%|保证|确保|毫无疑问|显然|必然|"
    r"总是|从不|最优|最佳|最好|最强|最快|"
    r"\b(?:first|only|unique|completely|perfect|guarantee|always|never|best|fastest)\b",
    re.IGNORECASE,
)
CAUSAL_RE = re.compile(r"证明|导致|使得|\b(?:proves?|causes?|leads to)\b", re.IGNORECASE)
SIGNIFICANCE_RE = re.compile(r"显著|\bsignificantly\b", re.IGNORECASE)
STAT_MARKER_RE = re.compile(
    r"p\s*[<=>]\s*0?\.\d+|p\s*值|p-value|置信区间|confidence interval|\bCI\b|显著性水平|α\s*=",
    re.IGNORECASE,
)
VAGUE_RE = re.compile(r"大量|许多|很多|极大|非常|明显|a lot|\bmany\b|\bvarious\b", re.IGNORECASE)
LIMITATION_RE = re.compile(
    r"局限|限制|不足|未来工作|threat to validity|limitation|future work", re.IGNORECASE
)
SUGGESTIONS = {
    "首次": "据我们所知，在本文调研范围内……",
    "首个": "据我们所知，在本文调研范围内……",
    "首创": "本文提出……（说明与已有工作的区别）",
    "唯一": "在……条件下，……",
    "完全": "在……条件下，……",
    "彻底": "显著/在……方面……",
    "完美": "在……指标上表现较好",
    "绝对": "在……范围内",
    "100%": "在……测试集上全部……（说明样本量）",
    "保证": "在……假设下",
    "确保": "在……条件下",
    "最优": "在……设置下优于……",
    "最佳": "在……设置下优于……",
    "最好": "在……设置下优于……",
    "最快": "在……设置下更快",
    "证明": "表明/支持……（除非有形式化证明）",
    "导致": "与……相关/可能促进……（除非有因果识别设计）",
    "使得": "与……相关/可能促进……",
    "显著": "在 p<0.05 下显著（需给出检验或 CI），或改用“明显”",
    "明显": "给出具体幅度或效应量",
    "大量": "给出数量或比例",
    "许多": "给出数量或比例",
    "很多": "给出数量或比例",
    "非常": "给出具体数值",
    "极大": "给出具体数值",
    "first": "to our knowledge, within the scope of this study",
    "only": "in this setting",
    "unique": "distinctive in ...",
    "completely": "largely / under ... conditions",
    "perfect": "strong on ... metric",
    "guarantee": "under ... assumptions",
    "always": "in the tested settings",
    "never": "not observed in ...",
    "best": "better than ... under ...",
    "fastest": "faster under ...",
    "proves": "supports / indicates (unless formally proved)",
    "prove": "support / indicate",
    "causes": "is associated with / may contribute to",
    "cause": "is associated with",
    "leads to": "is associated with",
    "significantly": "with a test statistic/CI, or use 'noticeably'",
    "many": "a stated number or fraction",
    "various": "list them",
}


def issue(severity, code, file=None, line=None, match=None, message="", context="", suggestion="", hint=""):
    return {
        "severity": severity, "code": code, "file": file, "line": line,
        "match": match, "message": message, "context": context,
        "suggestion": suggestion, "hint": hint,
    }


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def context_of(text, start, end, radius=24):
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    return text[left:right].replace("\n", " ").strip()


def suggestion_for(word):
    key = word.strip()
    if key in SUGGESTIONS:
        return SUGGESTIONS[key]
    return SUGGESTIONS.get(key.lower(), "")


def scan_text(text, file_name):
    issues = []
    for pattern, code, severity, message, hint in (
        (ABSOLUTE_RE, "ABSOLUTE_CLAIM", "WARN",
         "absolute or overclaiming wording", "Qualify the scope or state the condition; reviewers treat absolutes as red flags."),
        (CAUSAL_RE, "CAUSAL_CLAIM", "WARN",
         "causal wording; check whether the design supports it", "Use 表明/与……相关 unless a causal identification design or formal proof is provided."),
        (VAGUE_RE, "VAGUE_QUANTIFIER", "WARN",
         "vague quantifier; give a number or citation", "Replace with a concrete count, effect size, or reference to a table/figure."),
    ):
        for match in pattern.finditer(text):
            word = match.group(0)
            issues.append(issue(
                severity, code, file_name, line_of(text, match.start()), word,
                f"{message}: '{word}'", context_of(text, match.start(), match.end()),
                suggestion_for(word), hint,
            ))
    for match in SIGNIFICANCE_RE.finditer(text):
        window = text[max(0, match.start() - 150):min(len(text), match.end() + 150)]
        if not STAT_MARKER_RE.search(window):
            word = match.group(0)
            issues.append(issue(
                "WARN", "SIGNIFICANCE_NO_STAT", file_name, line_of(text, match.start()), word,
                f"significance wording without a nearby test statistic or CI: '{word}'",
                context_of(text, match.start(), match.end()),
                suggestion_for(word),
                "Report the test, p-value, confidence interval, or effect size nearby; otherwise use a descriptive word.",
            ))
    if not LIMITATION_RE.search(text):
        issues.append(issue(
            "WARN", "MISSING_LIMITATIONS", file_name, None, None,
            "no limitations / future-work / threat-to-validity section or phrase found",
            "", "", "Add a limitations paragraph covering scope, assumptions, data, and threats to validity.",
        ))
    return issues


def load_claims(path):
    path = Path(path)
    if not path.exists():
        raise ValueError(f"claims file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"{path.name}: invalid JSON: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("claims"), list):
        raise ValueError(f"{path.name}: expected an object with a 'claims' list")
    claims = []
    for index, item in enumerate(data["claims"], 1):
        if not isinstance(item, dict):
            raise ValueError(f"{path.name}: claim #{index} must be an object")
        claim_id = str(item.get("id", f"C{index}")).strip() or f"C{index}"
        text = str(item.get("text", "")).strip()
        evidence = item.get("evidence", [])
        if isinstance(evidence, str):
            evidence = [evidence]
        if not isinstance(evidence, list):
            evidence = []
        evidence = [str(e).strip() for e in evidence if str(e).strip()]
        claims.append({"id": claim_id, "text": text, "evidence": evidence})
    return claims


def audit(manuscript, claims=None, claims_file=None):
    text = Path(manuscript).read_text(encoding="utf-8-sig", errors="replace")
    file_name = Path(manuscript).name
    issues = scan_text(text, file_name)
    normalize = lambda value: re.sub(r"[\s，。；：、！？,.;:!?\"'“”‘’()（）]", "", value)
    normalized = normalize(text)
    claim_records = []
    if claims is not None:
        for claim in claims:
            found = bool(claim["text"]) and normalize(claim["text"]) in normalized
            claim_records.append({**claim, "found": found})
            if not claim["text"]:
                issues.append(issue(
                    "ERROR", "CLAIM_EMPTY", claims_file, None, claim["id"],
                    f"claim {claim['id']} has no text", "", "", "Add the claim text or remove the entry.",
                ))
                continue
            if not claim["evidence"]:
                issues.append(issue(
                    "ERROR", "CLAIM_NO_EVIDENCE", claims_file, None, claim["id"],
                    f"claim {claim['id']} has no evidence pointer",
                    claim["text"][:100], "",
                    "Link each claim to a table, figure, section, proof, or experiment ID.",
                ))
            if not found:
                issues.append(issue(
                    "WARN", "CLAIM_NOT_FOUND", claims_file, None, claim["id"],
                    f"claim {claim['id']} text was not found in the manuscript",
                    claim["text"][:100], "",
                    "The ledger may be stale; update the claim text or the manuscript.",
                ))
    issues.sort(key=lambda item: (
        SEV_ORDER[item["severity"]], item.get("file") or "", item.get("line") or 0, item["code"],
    ))
    counts = {sev: sum(1 for item in issues if item["severity"] == sev) for sev in SEV_ORDER}
    lines = len(text.splitlines())
    return {
        "summary": {
            "errors": counts["ERROR"], "warnings": counts["WARN"], "infos": counts["INFO"],
            "lines": lines, "chars": len(text), "claims": len(claim_records),
            "claims_found": sum(1 for c in claim_records if c["found"]),
        },
        "issues": issues,
        "claims": claim_records,
    }


def render_html(report):
    def h(value):
        return escape(str(value), quote=True)

    summary = report["summary"]
    head = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ClaimShield · Audit</title><style>
*{box-sizing:border-box}body{margin:0 auto;padding:5vw 4vw;max-width:1120px;
font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1e2a2d;background:#faf8f2}
header{font:bold 13px/1.2 ui-monospace,Consolas,monospace;letter-spacing:2.4px;color:#0b6158}
h1{font:normal clamp(30px,5vw,50px) Georgia,serif;margin:18px 0 6px}
p,small{color:#58686b}code,pre{font-family:ui-monospace,Consolas,monospace}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:22px 0}
.card{background:#fff;border:1px solid #e2ded2;border-radius:10px;padding:14px 16px}
.card b{display:block;font:700 28px/1.1 Georgia,serif;margin-bottom:4px}
.card span{font:600 11px/1.3 ui-monospace,Consolas,monospace;letter-spacing:1.2px;color:#6a787a}
.card.ERROR b{color:#b23a2a}.card.WARN b{color:#9a6a00}.card.INFO b{color:#2f5d8a}
section{margin:30px 0}h2{font:normal 24px/1.2 Georgia,serif;margin:0 0 12px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2ded2;font-size:14px}
th,td{padding:10px 12px;border-bottom:1px solid #ece8dc;text-align:left;vertical-align:top}
th{background:#f1eee4;font:600 11px/1.3 ui-monospace,Consolas,monospace;letter-spacing:1px;text-transform:uppercase;color:#526265}
.badge{display:inline-block;padding:2px 7px;border-radius:999px;font:700 11px/1.4 ui-monospace,Consolas,monospace}
.badge.ERROR{background:#f7dfd9;color:#9c2f20}.badge.WARN{background:#f6ecd0;color:#7c5600}
.badge.INFO{background:#e1ebf5;color:#275278}
.buttons{margin:0 0 12px}button{cursor:pointer;border:1px solid #cfc9b9;border-radius:7px;
margin:0 6px 6px 0;background:#fff;padding:8px 13px;font:600 12px/1 ui-monospace,Consolas,monospace}
button[aria-pressed=true]{background:#17383e;color:#fff;border-color:#17383e}
pre{margin:6px 0 0;white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;color:#4c5c5f}
.note{background:#fff;border-left:3px solid #0b6158;padding:12px 16px;margin:18px 0;color:#4c5c5f}
.table-wrap{overflow-x:auto}@media(max-width:760px){th,td{padding:8px;font-size:13px}}
</style><header>◩ &nbsp; CLAIM SHIELD &nbsp; / &nbsp; AUDIT</header>
<h1>Is every claim defensible?</h1>
<p>Defensive-writing audit of <b>""" + h(report["summary"]["lines"]) + """</b> line(s),
<b>""" + str(summary["claims"]) + """</b> claim-ledger item(s). Heuristic only; verify every
claim against the actual data and prior work.</p>"""

    cards = '<div class="cards">'
    for cls, key, label in (("ERROR", "errors", "ERROR"), ("WARN", "warnings", "WARN"), ("INFO", "infos", "INFO")):
        cards += f'<div class="card {cls}"><b>{summary[key]}</b><span>{label}</span></div>'
    cards += f'<div class="card"><b>{summary["lines"]}</b><span>LINES</span></div>'
    cards += f'<div class="card"><b>{summary["claims_found"]}/{summary["claims"]}</b><span>CLAIMS FOUND</span></div>'
    cards += "</div>"

    buttons = '<div class="buttons">'
    for label in ("ALL", "ERROR", "WARN", "INFO"):
        pressed = "true" if label == "ALL" else "false"
        buttons += f'<button class="filter" data-sev="{label}" aria-pressed="{pressed}" onclick="filterBy(this)">{label}</button>'
    buttons += "</div>"
    rows = []
    for item in report["issues"]:
        loc = item.get("file") or "input"
        if item.get("line"):
            loc += f":{item['line']}"
        detail = h(item["message"])
        if item.get("context"):
            detail += f'<pre>{h(item["context"])}</pre>'
        if item.get("suggestion"):
            detail += f'<br><small>建议 / try: {h(item["suggestion"])}</small>'
        rows.append(
            f'<tr data-sev="{h(item["severity"])}"><td><span class="badge {h(item["severity"])}">{h(item["severity"])}</span></td>'
            f'<td><code>{h(item["code"])}</code></td><td>{h(loc)}</td><td>{detail}</td><td>{h(item["hint"])}</td></tr>'
        )
    issues_html = (
        '<section id="issues"><h2>Issues</h2>' + buttons +
        '<div class="table-wrap"><table><thead><tr><th>Severity</th><th>Code</th><th>Location</th>'
        '<th>Finding</th><th>Suggested action</th></tr></thead><tbody>'
        + ("".join(rows) or '<tr><td colspan="5">No issues found.</td></tr>') + "</tbody></table></div></section>"
    )
    claim_rows = []
    for claim in report["claims"]:
        claim_rows.append(
            f'<tr><td>{h(claim["id"])}</td><td>{h(claim["text"])}</td>'
            f'<td>{h("; ".join(claim["evidence"]) or "—")}</td>'
            f'<td>{"yes" if claim["found"] else "no"}</td></tr>'
        )
    claims_html = ""
    if report["claims"]:
        claims_html = (
            '<section><h2>Claim ledger</h2><div class="table-wrap"><table><thead><tr>'
            '<th>ID</th><th>Claim</th><th>Evidence</th><th>Found in manuscript</th></tr></thead><tbody>'
            + "".join(claim_rows) + "</tbody></table></div></section>"
        )
    tail = """<div class="note">This is a heuristic writing check, not peer review and not proof
that a claim is true. Check every flagged phrase in context; keep the original meaning,
scope, and numbers. Reports may contain manuscript text; keep private drafts local.
<br><br>这是启发式写作检查，不是同行评审，也不能证明结论为真。请结合上下文核对每处措辞，
保留原意、范围和数值。报告含稿件文本，私有草稿请留在本地。</div>
<script>function filterBy(b){document.querySelectorAll("button.filter").forEach(
x=>x.setAttribute("aria-pressed", x===b));document.querySelectorAll("#issues tbody tr").forEach(
r=>{r.hidden = b.dataset.sev!=="ALL" && r.dataset.sev!==b.dataset.sev;});}</script></html>"""
    return head + cards + issues_html + claims_html + tail


def print_summary(report):
    s = report["summary"]
    print(f"ERROR {s['errors']}  WARN {s['warnings']}  INFO {s['infos']}  CLAIMS {s['claims']}")
    for item in report["issues"]:
        if item["severity"] == "INFO":
            continue
        loc = item.get("file") or "input"
        if item.get("line"):
            loc += f":{item['line']}"
        print(f"  {item['severity']:<5} {item['code']} {loc} — {item['message']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="print a quick writing profile")
    scan.add_argument("manuscript", type=Path)
    audit_p = sub.add_parser("audit", help="run the defensive-writing audit")
    audit_p.add_argument("manuscript", type=Path)
    audit_p.add_argument("--claims", type=Path)
    audit_p.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args(argv)
    try:
        if not args.manuscript.exists() or not args.manuscript.is_file():
            raise ValueError(f"manuscript not found: {args.manuscript}")
        text = args.manuscript.read_text(encoding="utf-8-sig", errors="replace")
        if args.command == "scan":
            report = audit(args.manuscript, None, None)
            s = report["summary"]
            print(f"Lines: {s['lines']}  Chars: {s['chars']}  Sentences: {len(re.findall(r'[。！？.!?]', text))}")
            print(f"Issues: ERROR {s['errors']} WARN {s['warnings']} INFO {s['infos']}")
            for item in report["issues"]:
                if item["severity"] != "INFO":
                    print(f"  {item['severity']:<5} {item['code']} line {item.get('line') or '-'} — {item['message']}")
            return 0
        claims = None
        claims_file = None
        if args.claims is not None:
            claims_file = args.claims.name
            claims = load_claims(args.claims)
        report = audit(args.manuscript, claims, claims_file)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        (args.out / "report.html").write_text(render_html(report), encoding="utf-8")
        print_summary(report)
        if report["summary"]["errors"]:
            return 2
        if report["summary"]["warnings"]:
            return 1
        return 0
    except (OSError, ValueError) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
