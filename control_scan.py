"""Compliance-control scan of token contracts. Read-only: eth_getCode, eth_getStorageAt, eth_call. Nothing is signed or sent.

For each token it follows proxies (EIP-1967 implementation + beacon slots, EIP-1167 clones), then looks for the
4-byte selectors of common control functions in the runtime code, then asks the view functions for live state.

Usage: python control_scan.py <rpc> <tokens.json> <out.json> [block]     (tokens.json: list of {"address_hash", "symbol", "name"})
"""
import json
import sys
import time
import urllib.request
from Crypto.Hash import keccak

IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
BEACON_SLOT = "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"
ZOS_SLOT = "0x7050c9e0f4ca769c69bd3a8ef740bc37934f8e2c036e5a723fd8ee048ed3f8c3"  # older OpenZeppelin proxies (e.g. FiatTokenProxy)

# control family -> function signatures; a family counts as present if any one selector is in the code
FAMILIES = {
    "pause": ["pause()", "unpause()", "paused()"],
    "freeze": ["freeze(address)", "unfreeze(address)", "isFrozen(address)", "frozen(address)", "freezeAccount(address)",
               "setAddressFrozen(address,bool)", "freezePartialTokens(address,uint256)"],
    "blocklist": ["blacklist(address)", "unBlacklist(address)", "isBlacklisted(address)", "addToBlacklist(address)",
                  "isBlocked(address)", "blockAccount(address)", "addToBlocklist(address)", "isBlocklisted(address)"],
    "allowlist": ["isWhitelisted(address)", "addToWhitelist(address)", "isAllowed(address)", "isAllowlisted(address)",
                  "addToAllowlist(address)", "isVerified(address)", "identityRegistry()", "canTransfer(address,address,uint256)"],
    "forced_transfer": ["forcedTransfer(address,address,uint256)", "forceTransfer(address,address,uint256)",
                        "seize(address,uint256)", "wipeFrozenAddress(address)", "recover(address,address,uint256)"],
    "roles": ["hasRole(bytes32,address)", "grantRole(bytes32,address)", "getRoleAdmin(bytes32)"],
    "owner": ["owner()", "transferOwnership(address)"],
    "mint_burn": ["mint(address,uint256)", "burn(address,uint256)", "burnFrom(address,uint256)", "issue(uint256)"],
    "upgrade": ["upgradeTo(address)", "upgradeToAndCall(address,bytes)"],
}


def sel(sig):
    return keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


SELECTORS = {f: {s: sel(s) for s in sigs} for f, sigs in FAMILIES.items()}


class Rpc:
    def __init__(self, url):
        self.url, self.calls = url, 0

    def __call__(self, method, *params):
        self.calls += 1
        body = json.dumps({"jsonrpc": "2.0", "id": self.calls, "method": method, "params": list(params)}).encode()
        req = urllib.request.Request(self.url, body, {"Content-Type": "application/json", "User-Agent": "control-scan"})
        for attempt in range(3):
            try:
                r = json.loads(urllib.request.urlopen(req, timeout=30).read())
                time.sleep(0.05)  # stay gentle on a shared public RPC
                return r.get("result"), r.get("error")
            except OSError:
                time.sleep(1 + attempt)
        raise RuntimeError(f"{method} failed 3 times")


def must(rpc, method, *params):
    """For reads the scan cannot do without: an RPC error stops the run instead of looking like 'no code'."""
    out, err = rpc(method, *params)
    if err or out is None:
        raise RuntimeError(f"{method} {params[:1]} failed: {err}")
    return out


def addr_from_word(word):
    a = "0x" + (word or "0x0")[-40:].rjust(40, "0")
    return None if int(a, 16) == 0 else a


def resolve(rpc, addr, block):
    """Returns (logic code, how it was found, the address's own code)."""
    code = must(rpc, "eth_getCode", addr, block).lower()
    if code.startswith("0x363d3d373d3d3d363d73") and len(code) == 2 + 90:  # EIP-1167 clone
        impl = "0x" + code[22:62]
        return must(rpc, "eth_getCode", impl, block).lower(), f"clone of {impl}", code
    for slot, label in ((IMPL_SLOT, "EIP-1967 proxy"), (ZOS_SLOT, "OpenZeppelin legacy proxy")):
        impl = addr_from_word(must(rpc, "eth_getStorageAt", addr, slot, block))
        if impl:
            return must(rpc, "eth_getCode", impl, block).lower(), f"{label} -> {impl}", code
    if "4469616d6f6e64" in code:  # "Diamond" in the revert string: EIP-2535, logic sits in facets
        out = rpc("eth_call", {"to": addr, "data": "0x" + sel("facetAddresses()")}, block)[0] or "0x"
        words = [out[2 + i:2 + i + 64] for i in range(0, len(out) - 2, 64)]
        facets = [addr_from_word(w) for w in words[2:2 + int(words[1], 16)]] if len(words) > 1 else []
        logic = "".join(must(rpc, "eth_getCode", f, block)[2:].lower() for f in facets if f)
        return "0x" + logic, f"EIP-2535 diamond, {len(facets)} facets", code
    beacon = addr_from_word(must(rpc, "eth_getStorageAt", addr, BEACON_SLOT, block))
    if beacon:
        impl = addr_from_word(rpc("eth_call", {"to": beacon, "data": "0x" + sel("implementation()")}, block)[0])
        if impl:
            return must(rpc, "eth_getCode", impl, block).lower(), f"beacon proxy -> {impl}", code
    return code, "direct", code


def view(rpc, to, sig, block, arg=""):
    out, err = rpc("eth_call", {"to": to, "data": "0x" + sel(sig) + arg}, block)
    return None if err or not out or out == "0x" else out


def scan_one(rpc, t, block):
    addr = t["address_hash"]
    logic, how, outer = resolve(rpc, addr, block)
    code = logic + outer[2:]  # a proxy's own admin functions count too
    found = {f: sorted(s for s, h in sels.items() if "63" + h in code) for f, sels in SELECTORS.items()}
    live = {}
    p = view(rpc, addr, "paused()", block)
    if p is not None:
        live["paused"] = int(p, 16) == 1
    o = view(rpc, addr, "owner()", block)
    if o is not None:
        live["owner"] = addr_from_word(o)
    # a selector in the code is a hint; a view function that answers on the live chain is a confirmation
    zero = "00" * 32
    probes = {"freeze": ["isFrozen(address)", "frozen(address)"], "blocklist": ["isBlacklisted(address)", "isBlocked(address)", "isBlocklisted(address)"],
              "allowlist": ["isWhitelisted(address)", "isAllowed(address)", "isAllowlisted(address)", "isVerified(address)", "identityRegistry()"],
              "roles": ["hasRole(bytes32,address)"]}
    answers = set()
    for f, sigs in probes.items():
        for s in sigs:
            n_args = 0 if s.endswith("()") else s.count(",") + 1
            if s in found[f] and view(rpc, addr, s, block, zero * n_args) is not None:
                answers.add(f)
    live["answers"] = sorted(answers)
    return {"address": addr, "symbol": t["symbol"], "name": t["name"], "holders": int(t.get("holders_count") or 0),
            "code_bytes": (len(logic) - 2) // 2, "code_hash": keccak.new(digest_bits=256, data=bytes.fromhex(logic[2:])).hexdigest()[:16],
            "resolved": how,
            "families": [f for f, v in found.items() if v], "selectors": {f: v for f, v in found.items() if v}, "live": live}


def main(url, tokens_path, out_path, at_block=None):
    rpc = Rpc(url)
    block = hex(int(at_block)) if at_block else must(rpc, "eth_blockNumber")  # pin a block to reproduce a saved run
    chain = int(must(rpc, "eth_chainId"), 16)
    tokens = [t for t in json.load(open(tokens_path, encoding="utf-8")) if t.get("type", "ERC-20") == "ERC-20"]
    rows = []
    for t in tokens:
        r = scan_one(rpc, t, block)
        rows.append(r)
        print(f"{r['symbol'][:10]:<11}{r['address'][:10]}..  {','.join(r['families']) or '-'}"
              + (f"  paused={r['live']['paused']}" if "paused" in r["live"] else ""), flush=True)
    out = {"chain_id": chain, "block": int(block, 16), "rpc": url, "rpc_calls": rpc.calls,
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tokens": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), indent=1)
    print(f"\n{len(rows)} tokens at block {int(block, 16):,} on chain {chain}, {rpc.calls} read-only calls -> {out_path}")


if __name__ == "__main__":
    assert sel("transfer(address,uint256)") == "a9059cbb" and sel("paused()") == "5c975abb"
    main(*sys.argv[1:])
