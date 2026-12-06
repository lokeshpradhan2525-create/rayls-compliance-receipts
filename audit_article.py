"""Ties every number in the article to the data. Each line: the sentence fragment that must appear, built from a
recomputed value. If the data and the text drift apart, the fragment is missing and the audit fails.

Usage: python audit_article.py <research dir> <article.md>
"""
import re
import sys
from pathlib import Path
from summary import summarise
from control_scan import FAMILIES


def expected(s):
    f = s["families"]
    n = s["with_code"]
    rows = {"Issuer mint and burn": f["mint_burn"], "Pause switch": f["pause"], "Role-based access (several admin roles)": f["roles"],
            "Allowlist or pre-transfer check": f["allowlist"], "Single owner account": f["owner"], "Blocklist": f["blocklist"],
            "Forced transfer (recovery)": f["forced_transfer"], "Freeze one account": f["freeze"]}
    tested = n - 2  # two tokens have no holder (checked below)
    return [f"block {s['block']:,}", f"read calls to the public RPC: {s['rpc_calls']} of them",
            f"Of {n} token contracts with code, {s['any_transfer_control']} carry at least one transfer control",
            f"{s['upgradeable']} of the {n} can have their logic upgraded",
            f"None of the {s['has_paused_view']} tokens with a pause switch was paused" if s["paused_now"] == 0 else "PAUSED>0",
            f"{s['one_holder']} of the {n} had one holder or none", f"the {n} come from {s['templates']} distinct pieces",
            f"The answer matched the outcome on {s['cantransfer_agree']} of {s['cantransfer']}",
            f"two said no" if s["cantransfer_refused"] == 2 else "REFUSED!=2",
            f"they agreed on {s['abi_agree']} of {s['abi_verified']}", f"{s['abi_verified']} of the {n} Rayls tokens have verified source",
            f"The explorer listed {s['indexed_erc20'] + 3} tokens. I left out 3 NFT collections", f"That leaves {n}.",
            f"the transfer simulation covered {tested}", f"The scan looks for {sum(len(v) for v in FAMILIES.values())} common control functions",
            f"For the seven tokens I could test this way" if s["cantransfer"] == 7 else "CT!=7", f"16:48 UTC" if s["utc"].startswith("2026-12-06T16:48") else "UTC?"] \
        + [f"| {k} | {v} |" for k, v in rows.items()]


def main(d, article):
    s = summarise(Path(d))
    text = Path(article).read_text("utf-8")
    import json
    sim = json.loads((Path(d) / "transfer_sim_mainnet.json").read_text("utf-8"))
    tokens = json.loads((Path(d) / "tokens_mainnet.json").read_text("utf-8"))
    extra = [("explorer list = 57 ERC-20 + 3 NFT", len(tokens) == 60 and sum(t["type"] == "ERC-721" for t in tokens) == 3),
             ("2 tokens with no holder", sum(1 for r in sim["tokens"] if "excluded" not in r and r["one_from_holder"] is None) == 2),
             ("RCV x2 refused with Unauthorized()", sum(1 for r in sim["tokens"] if r.get("one_from_holder") and r["one_from_holder"].get("reason") == "Unauthorized()" and r["symbol"] == "RCV") == 2),
             ("USDr excluded", s["excluded"] == ["USDr"]),
             ("repeat scan at the same block: 57 identical rows", json.loads((Path(d) / "controls_mainnet_repeat.json").read_text("utf-8"))["tokens"]
              == json.loads((Path(d) / "controls_mainnet.json").read_text("utf-8"))["tokens"] and "All 57 rows came back identical" in text),
             ("reference: USDC has 5 families, WETH9 none", s["reference"] == {"USDC": ["pause", "blocklist", "owner", "mint_burn", "upgrade"], "WETH9": []})]
    bad = [e for e in expected(s) if e not in text] + [l for l, ok in extra if not ok]
    for e in expected(s):
        print(("ok   " if e in text else "MISS ") + e)
    for l, ok in extra:
        print(("ok   " if ok else "MISS ") + l)
    left = re.findall(r"\{\{\w+\}\}", text)
    print(f"placeholders still to fill: {left or 'none'}", file=sys.stderr)
    print()
    print("ARTICLE MATCHES DATA" if not bad else f"{len(bad)} MISMATCHES")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
