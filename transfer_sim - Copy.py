"""Asks each scanned token, with eth_call only (read-only: nothing is signed, sent or stored on-chain), two things:

  1. its own rule:  the allowlist / canTransfer view functions the scan found, for the largest holder and for an
                    unknown address (0x2222...)
  2. its behaviour: A. transfer 0 units, unknown address -> unknown address
                    B. transfer 1 base unit, largest holder (public, from the explorer) -> unknown address

A pass counts only when transfer() returns true (or returns nothing, as some older tokens do). Refusals are sorted by
their revert reason: a balance error is not a compliance rule.

Usage: python transfer_sim.py <rpc> <explorer api> <controls.json> <out.json>
"""
import json
import sys
import urllib.request
from control_scan import Rpc, sel

SENDER = "0x1111111111111111111111111111111111111111"    # nobody's wallet: no allowlist entry, no balance
RECEIVER = "0x2222222222222222222222222222222222222222"
KNOWN_ERRORS = {"0x0522e404": "CannotTransfer(address,address,uint256,uint256)", "0x82b42900": "Unauthorized()"}  # cast 4byte
word = lambda a: a[2:].lower().rjust(64, "0")


def reason(err):
    """Decodes Error(string) revert data; custom errors are named when known."""
    data = (err or {}).get("data") or ""
    if isinstance(data, dict):
        data = data.get("data", "")
    if data.startswith("0x08c379a0") and len(data) >= 138:
        n = int(data[74:138], 16)
        return bytes.fromhex(data[138:138 + 2 * n]).decode("utf-8", "replace")
    if len(data) >= 10:
        return KNOWN_ERRORS.get(data[:10], "custom error " + data[:10])
    return (err or {}).get("message", "reverted")


def kind(r):
    if r is None:
        return "-"
    if r["ok"]:
        return "passes"
    return "balance" if "balance" in r["reason"].lower() else "REFUSED"


def top_holder(api, token):
    req = urllib.request.Request(f"{api}/tokens/{token}/holders", headers={"User-Agent": "control-scan"})
    items = json.loads(urllib.request.urlopen(req, timeout=30).read()).get("items") or []
    return items[0]["address"]["hash"] if items else None


def transfer(rpc, token, sender, amount, block):
    data = "0x" + sel("transfer(address,uint256)") + word(RECEIVER) + hex(amount)[2:].rjust(64, "0")
    out, err = rpc("eth_call", {"from": sender, "to": token, "data": data}, block)
    if err is not None:
        return {"ok": False, "reason": reason(err)}
    if out in (None, "0x"):
        return {"ok": True, "returned": "nothing"}
    return {"ok": int(out, 16) == 1, "returned": "true" if int(out, 16) == 1 else "false", "reason": None if int(out, 16) == 1 else "returned false"}


def rules(rpc, t, holder, block):
    """The token's own allowlist answers. Only view functions the scan found in its code are asked."""
    found = t["selectors"].get("allowlist", [])
    out = {}
    for s in found:
        if s.endswith("(address)"):
            for who, a in (("holder", holder), ("unknown", RECEIVER)):
                if a:
                    r, err = rpc("eth_call", {"to": t["address"], "data": "0x" + sel(s) + word(a)}, block)
                    if not err and r and r != "0x":
                        out[f"{s.split('(')[0]}({who})"] = int(r[:66], 16) != 0
        elif s == "canTransfer(address,address,uint256)" and holder:
            r, err = rpc("eth_call", {"to": t["address"], "data": "0x" + sel(s) + word(holder) + word(RECEIVER) + "1".rjust(64, "0")}, block)
            if not err and r and r != "0x":
                out["canTransfer(holder->unknown, 1)"] = int(r[:66], 16) != 0
    return out


def main(url, api, controls_path, out_path):
    rpc = Rpc(url)
    scan = json.load(open(controls_path, encoding="utf-8"))
    block = hex(scan["block"])  # same block as the scan, so the results line up
    rows = []
    for t in scan["tokens"]:
        if t["code_bytes"] <= 1:  # e.g. a native system token: its rules live in the client, not in EVM code
            rows.append({"address": t["address"], "symbol": t["symbol"], "excluded": "no contract bytecode"})
            print(f"{t['symbol'][:10]:<11} excluded: no contract bytecode", flush=True)
            continue
        holder = top_holder(api, t["address"])
        h_code = (rpc("eth_getCode", holder, block)[0] or "0x") if holder else "0x"
        a = transfer(rpc, t["address"], SENDER, 0, block)
        b = transfer(rpc, t["address"], holder, 1, block) if holder else None
        rows.append({"address": t["address"], "symbol": t["symbol"], "families": t["families"], "holder": holder,
                     "holder_is_contract": len(h_code) > 2, "holder_is_owner": holder is not None and holder.lower() == (t["live"].get("owner") or "").lower(),
                     "rules": rules(rpc, t, holder, block), "zero_from_unknown": a, "one_from_holder": b})
        why = (b or {}).get("reason") or a.get("reason") or ""
        print(f"{t['symbol'][:10]:<11} A {kind(a):<8} B {kind(b):<8} {why[:48]}", flush=True)
    json.dump({"block": scan["block"], "unknown_sender": SENDER, "receiver": RECEIVER, "tokens": rows},
              open(out_path, "w", encoding="utf-8"), indent=1)
    tested = [r for r in rows if r.get("one_from_holder")]
    refused = [r for r in tested if kind(r["one_from_holder"]) == "REFUSED"]
    print(f"\n{len(rows) - len([r for r in rows if 'excluded' in r])} tokens with contract code; {len(tested)} with a holder to test from")
    print(f"refused by a rule (not a balance error): {len(refused)} -> " + ", ".join(sorted({r['one_from_holder']['reason'] for r in refused})))


if __name__ == "__main__":
    err = {"data": "0x08c379a0" + "20".rjust(64, "0") + "4".rjust(64, "0") + b"nope".hex().ljust(64, "0")}
    assert reason(err) == "nope" and reason({"data": "0x82b42900"}) == "Unauthorized()"
    assert kind({"ok": False, "reason": "BRLN: insufficient balance"}) == "balance"
    main(*sys.argv[1:])
