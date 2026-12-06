"""Turns the three result files into the numbers the article uses. Every count printed here is recomputed from data.

Usage: python summary.py <research dir>
"""
import json
import sys
from collections import Counter
from pathlib import Path

LABELS = {"pause": "pause switch", "freeze": "freeze an account", "blocklist": "blocklist", "allowlist": "allowlist / transfer check",
          "forced_transfer": "forced transfer (recovery)", "roles": "role-based access", "owner": "single owner",
          "mint_burn": "issuer mint / burn", "upgrade": "upgrade function in code"}


def summarise(d):
    scan, sim, abi, ref = (json.loads((d / f).read_text("utf-8")) for f in
                           ("controls_mainnet.json", "transfer_sim_mainnet.json", "abi_crosscheck_mainnet.json", "controls_eth_reference.json"))
    toks = [t for t in scan["tokens"] if t["code_bytes"] > 1]
    s = {"indexed_erc20": len(scan["tokens"]), "with_code": len(toks), "excluded": [t["symbol"] for t in scan["tokens"] if t["code_bytes"] <= 1],
         "block": scan["block"], "rpc_calls": scan["rpc_calls"], "utc": scan["utc"],
         "families": Counter(f for t in toks for f in t["families"]),
         "any_transfer_control": sum(bool({"pause", "freeze", "blocklist", "allowlist", "forced_transfer"} & set(t["families"])) for t in toks),
         "upgradeable": sum("proxy" in t["resolved"] or "diamond" in t["resolved"] or "upgrade" in t["families"] for t in toks),
         "paused_now": sum(t["live"].get("paused") is True for t in toks), "has_paused_view": sum("paused" in t["live"] for t in toks),
         "one_holder": sum(t["holders"] <= 1 for t in toks), "templates": len({t["code_hash"] for t in toks})}
    ct = [r for r in sim["tokens"] if "canTransfer(holder->unknown, 1)" in r.get("rules", {})]
    s["cantransfer"] = len(ct)
    s["cantransfer_agree"] = sum(r["rules"]["canTransfer(holder->unknown, 1)"] == r["one_from_holder"]["ok"] for r in ct)
    s["cantransfer_refused"] = sum(not r["one_from_holder"]["ok"] for r in ct)
    s["refused_by_rule"] = sorted({r["one_from_holder"]["reason"] for r in sim["tokens"] if r.get("one_from_holder") and not r["one_from_holder"]["ok"]
                                   and "balance" not in r["one_from_holder"]["reason"].lower()})
    s["abi_verified"], s["abi_agree"] = len(abi["tokens"]), sum(r["agree"] for r in abi["tokens"])
    s["reference"] = {t["symbol"]: t["families"] for t in ref["tokens"]}
    return s


def main(d):
    s = summarise(Path(d))
    print(f"Rayls mainnet (chain 72957), block {s['block']:,}, {s['utc']}, {s['rpc_calls']} read-only RPC calls")
    print(f"ERC-20 tokens indexed by the explorer: {s['indexed_erc20']}  (excluded, no contract bytecode: {', '.join(s['excluded'])})")
    print(f"scanned: {s['with_code']}   distinct logic bytecodes: {s['templates']}   with 1 holder or fewer: {s['one_holder']}\n")
    for f, label in LABELS.items():
        print(f"  {label:<28}{s['families'][f]:>3} of {s['with_code']}")
    print(f"\n  at least one transfer control  {s['any_transfer_control']} of {s['with_code']}")
    print(f"  upgradeable (upgradeable proxy, diamond, or upgrade function)  {s['upgradeable']} of {s['with_code']}")
    print(f"  paused right now               {s['paused_now']} of {s['has_paused_view']} that expose paused()")
    print(f"\ncanTransfer() answer = what a transfer does: {s['cantransfer_agree']} of {s['cantransfer']}  ({s['cantransfer_refused']} said no and refused)")
    print(f"refusal reasons seen: {', '.join(s['refused_by_rule'])}")
    print(f"bytecode scan = verified ABI: {s['abi_agree']} of {s['abi_verified']}")
    print(f"reference tokens on Ethereum: {s['reference']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../research")
