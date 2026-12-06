# Rayls compliance receipts

Read-only checks behind the article *How can institutions use DeFi and stay compliant?* (6 December 2026).

They count the compliance controls built into the ERC-20 tokens on the Rayls Public Chain (mainnet, chain 72957), then test whether those controls actually stop a transfer. Every call is a read: `eth_getCode`, `eth_getStorageAt`, `eth_call`, plus the public explorer API. Nothing is signed or sent, and no private key is used.

## Run it

Python 3.10+ and `pycryptodome` (`pip install pycryptodome`).

```
python control_scan.py https://mainnet-rpc.rayls.com tokens_mainnet.json controls_mainnet.json 15920446
python transfer_sim.py https://mainnet-rpc.rayls.com https://explorer.rayls.com/api/v2 controls_mainnet.json transfer_sim_mainnet.json
python abi_crosscheck.py https://explorer.rayls.com/api/v2 controls_mainnet.json abi_crosscheck_mainnet.json
python summary.py .
python audit_article.py . article.md
```

The public RPC keeps old state for only a few hours (about 15,000 blocks when I checked), so the pinned block 15,920,446 will soon return `state ... is pruned` and the script will stop with that error. Leave off the last argument to scan the latest block instead; totals can differ.

These commands overwrite the saved JSON files. Copy them first if you want to compare. `transfer_sim.py` asks the explorer for each token's largest holder today, so a rerun can test from a different address than the saved run.

Allowlist and transfer-check views on other tokens were read, but this repo does not test what they gate; only the seven `canTransfer` tokens were checked against a simulated transfer.

## Files

| File | What it does |
|---|---|
| `control_scan.py` | Follows proxies (EIP-1967, older OpenZeppelin, beacon, EIP-1167 clones, EIP-2535 diamonds), finds 42 control functions by selector, reads `paused()`, `owner()` and allowlist views |
| `transfer_sim.py` | Asks each token's `canTransfer` / allowlist views, then simulates a 1-unit transfer from its largest holder to a new address with `eth_call` |
| `abi_crosscheck.py` | Rebuilds the control list from verified source on the explorer and compares it with the bytecode scan |
| `summary.py` | Every count used in the article |
| `audit_article.py` | Checks every number in `article.md` against the data |
| `tokens_mainnet.json` | The explorer's token list (60 tokens: 57 ERC-20, 3 NFT) |
| `controls_mainnet.json` | Scan at block 15,920,446; `controls_mainnet_repeat.json` is a second run at the same block |
| `controls_eth_reference.json` | Known-answer run on Ethereum: USDC (has controls) and WETH9 (has none) |
| `sources.md` | Primary sources for the non-chain facts |

## Limits

A function in a contract shows a capability, not how often it is used or who holds the keys. USDr is left out: it is the chain's gas token at a system address with no contract code. Private Networks and Sovereign ledgers are not public, so they are not covered.
