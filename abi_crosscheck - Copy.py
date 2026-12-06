"""Second opinion on the bytecode scan: for every token whose source is verified on the explorer, read the published
ABI (of the implementation, for proxies) and work out the control families from it. Then compare with what the
bytecode scan found. Explorer reads only.

Usage: python abi_crosscheck.py <explorer api> <controls.json> <out.json>
"""
import json
import re
import sys
import time
import urllib.request
from control_scan import FAMILIES


def get(api, path):
    req = urllib.request.Request(f"{api}{path}", headers={"User-Agent": "control-scan"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except OSError:
        return {}
    finally:
        time.sleep(0.2)


def abi_sigs(abi):
    return {f"{x['name']}({','.join(i['type'] for i in x.get('inputs', []))})" for x in abi or [] if x.get("type") == "function"}


def main(api, controls_path, out_path):
    scan = json.load(open(controls_path, encoding="utf-8"))
    rows = []
    for t in scan["tokens"]:
        m = re.search(r"0x[0-9a-f]{40}", t["resolved"])
        targets = [t["address"]] + ([m.group(0)] if m else [])
        sigs, verified = set(), False
        for a in targets:
            sc = get(api, f"/smart-contracts/{a}")
            if sc.get("is_verified"):
                verified = True
                sigs |= abi_sigs(sc.get("abi"))
        if not verified:
            continue
        from_abi = sorted(f for f, fs in FAMILIES.items() if sigs & set(fs))
        rows.append({"symbol": t["symbol"], "address": t["address"], "from_abi": from_abi, "from_bytecode": sorted(t["families"]),
                     "agree": from_abi == sorted(t["families"])})
        r = rows[-1]
        print(f"{t['symbol'][:10]:<11} {'same' if r['agree'] else 'DIFF'}  abi={','.join(from_abi) or '-'}"
              + ("" if r["agree"] else f"  bytecode={','.join(r['from_bytecode'])}"), flush=True)
    json.dump({"block": scan["block"], "tokens": rows}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(f"\n{len(rows)} of {len(scan['tokens'])} tokens verified on the explorer; bytecode and ABI agree on {sum(r['agree'] for r in rows)}")


if __name__ == "__main__":
    assert abi_sigs([{"type": "function", "name": "paused", "inputs": []}]) == {"paused()"}
    main(*sys.argv[1:])
