# ClaimShield · 防御性写作检查

审稿人最容易抓住的句子：“本文首次提出”“完全优于”“显著提升”“证明了……导致……”。

ClaimShield 是一个智能体 Skill 加离线 Python 检查器，用来检查论文/技术写作中的过度声称与证据缺口：绝对化措辞、因果化措辞、没有附近统计量或置信区间的“显著”、模糊数量词、缺少局限性，以及 claim 台账里没有证据或正文已找不到的主张。

## 一分钟体验

在项目根目录用 Python 3.9 或更高版本执行，无需第三方依赖。

```sh
python skills/claim-shield/scripts/claim_shield.py scan demo/draft.md
python skills/claim-shield/scripts/claim_shield.py audit demo/draft.md --claims demo/claims.json --out demo/preview
```

打开 `demo/preview/report.html`。合成示例故意包含绝对化措辞、因果化措辞、没有统计量的“显著”、模糊数量词、一条没有证据的 claim，以及一条正文中找不到的 claim。检查结果为 **1 个 ERROR、7 个 WARN、0 个 INFO**，退出码为 2。

## 检查内容

| 级别 | 检查 |
|---|---|
| ERROR | claim 台账缺少证据、空 claim |
| WARN | 绝对化/过度声称措辞、因果化措辞、“显著”附近没有 p 值/置信区间、模糊数量词、缺少局限性、台账 claim 正文找不到 |

完整规则见 [规则说明](skills/claim-shield/references/rules.md)。

## 让智能体使用

把整个 `skills/claim-shield` 文件夹复制到智能体的 skill 目录（`$CODEX_HOME/skills`、`~/.codex/skills` 或 `.claude/skills`）。新开会话后试试：

> 用 $claim-shield 检查我的草稿里有没有过度声称、没有依据的因果/显著措辞、缺失的局限性，以及没有证据的主张。给出文件行号、上下文和保留原意的最小改写。

## 范围与限制

- 离线、只用 Python 标准库、不联网。
- 仅做启发式措辞检查，不是同行评审，也不证明主张为真。
- 改写建议只是选项，必须保留原意、范围和数值。
- 报告包含稿件文本，私有草稿请留在本地。

## 许可证

MIT。示例数据全部为合成数据，不包含任何私有信息。
