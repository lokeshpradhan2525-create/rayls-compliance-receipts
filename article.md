# How can institutions use DeFi and stay compliant?

[SUBTITLE: Put the rules where the money moves: in the token, in the venue, or in the chain. I read 56 token contracts on Rayls mainnet to see which rules issuers actually deploy.]

Institutions use DeFi and stay compliant by moving their compliance rules onchain, into the token, the venue or the chain itself, so that a trade which breaks a rule cannot settle. Public liquidity stays open, while identity checks, transfer limits, freezes and a full view for the auditor sit with the institution and its supervisor.

That is the short answer. The rest of this piece shows the four places those rules can live, where Rayls fits, and what I found when I counted the controls built into 56 token contracts on the Rayls Public Chain on 6 December 2026, using read-only calls only.

[IMAGE: cover]

## What does "compliant" mean for a bank that touches DeFi?

For a regulated institution, compliant means five things can be shown to a supervisor at any time: who it dealt with, that none of them was sanctioned, that the right data travelled with each transfer, that its positions were not exposed to competitors, and that it can stop or reverse a bad transfer.

Those five come from existing rules, not from crypto. Know-your-customer and sanctions screening apply to any bank. The FATF "Travel Rule" asks for sender and receiver details to move with a transfer: in its July 2026 update, the FATF said 83% of surveyed jurisdictions had passed Travel Rule laws, up from 73% in 2025, and warned that DeFi may become a growing gap as banks and other regulated firms do more business there ([FATF, July 2026](https://www.fatf-gafi.org/en/news/targeted-updated-va-vasps-2026.html)).

A plain DeFi pool offers none of the five by default. Anyone can trade, every balance is public, and nothing can be undone. So the question is not "can a bank use DeFi?" but "where do the five checks go?"

[IMAGE: needs]
_Five things a supervisor can ask for, and where each one can be enforced_

## Where can the compliance rules live?

There are four places, and most real deployments combine two or more.

1. **Inside the token.** The asset itself checks every transfer. ERC-3643 (T-REX) is the best-known standard: each token points to an identity registry and a compliance module, and a transfer only goes through if both say yes ([EIP-3643](https://eips.ethereum.org/EIPS/eip-3643)). A pause switch, an account freeze and a forced transfer for recovery are common extras.
2. **Inside the venue.** A lending market or exchange admits only approved users on one side. Aave Horizon, a separate licensed instance of Aave forked from V3.3, lets only issuer-allowlisted users supply tokenised real-world assets as collateral, while its USDC, RLUSD and GHO pools stay open to any lender. Aave's own documentation says compliance there "is enforced at the asset level by the RWA token's native smart contract" ([Aave docs](https://aave.com/docs/aave-v3/horizon)). The venue relies on the token.
3. **In a compliance service the contracts call.** Chainlink's Automated Compliance Engine, announced on 30 June 2025 with Apex Group, GLEIF and the ERC-3643 Association, lets an issuer write policies (jurisdiction, identity, limits) once and have contracts check them before acting ([Chainlink ACE](https://chain.link/automated-compliance-engine)).
4. **In the chain itself.** The network decides who can take part and who can see what. This is the Rayls approach, described in the next section.

[IMAGE: layers]
_The four places a rule can live. A token rule travels with the asset wherever it goes._

## How does Rayls let institutions use DeFi without going public?

Rayls splits the job across three connected EVM environments, each with its own permission model ([Rayls docs](https://docs.rayls.com/docs/rayls-high-level-architecture)):

- **Rayls Sovereign** is a private chain that one institution runs for itself.
- **A Rayls Private Network** joins several Sovereign ledgers under rules the members set. Membership is permissioned and every transaction is private by default.
- **The Rayls Public Chain** is open to anyone. This is where DeFi protocols live and where institutional and public liquidity meet.

An institution can issue an asset privately, then move it to the Public Chain for distribution. The docs also describe supervisory controls. A Private Network operator can freeze a member institution: a frozen member can no longer send messages, tokens or private transfers to the others, and nothing it holds is moved or burned ([Rayls docs: freezing participants](https://docs.rayls.com/docs/freezing-participants)).

Privacy comes from Enygma, which uses zero-knowledge proofs so the chain can check a transfer is valid without seeing its contents. The design rule is spelt out in the docs: Enygma Public "shields payments from the public, not from the auditor" ([Rayls docs: who sees what](https://docs.rayls.com/docs/enygma-public-who-sees-what)). The auditor of a deployment can read every shielded payment, including who paid whom and how much, but cannot spend or freeze anyone's funds. Enygma Public is a testnet pilot today, at enygma-testnet.rayls.com, with Rayls as the testnet auditor.

That covers the chain layer. Tokens on the Public Chain can still add their own rules, so I went and counted them.

## Which compliance controls do tokens on Rayls mainnet actually have?

I read every ERC-20 token the Rayls mainnet explorer had indexed at block 15,920,446 (6 December 2026, 16:48 UTC), using only read calls to the public RPC: 428 of them, with nothing signed or sent. Of 56 token contracts with code, 39 carry at least one transfer control: a pause switch, an account freeze, a blocklist, an allowlist or transfer check, or a forced transfer.

| Control found in the contract | Tokens (of 56) |
|---|---|
| Issuer mint and burn | 42 |
| Pause switch | 36 |
| Role-based access (several admin roles) | 31 |
| Allowlist or pre-transfer check | 30 |
| Single owner account | 21 |
| Blocklist | 20 |
| Forced transfer (recovery) | 7 |
| Freeze one account | 3 |

38 of the 56 can have their logic upgraded, either because they sit behind an upgradeable proxy or a diamond proxy, or because the contract has an upgrade function. None of the 36 tokens with a pause switch was paused at that block.

[IMAGE: controls]
_Controls found in 56 token contracts on Rayls mainnet, block 15,920,446_

Who deploys these? The token names tell part of the story: a bridged Brazilian real stablecoin (BRL1.p), tokens named BRLN and BRLT, receivables (RCV, nmRcv), a debenture series (1-DEB-PILAR) and bank certificate-of-deposit tests (CDBTST01) sit next to bridged USDC.e and USD₮0. Many are early or test issues: 33 of the 56 had one holder or none, and the 56 come from 37 distinct pieces of contract code, because issuers reuse templates.

## Do the rules actually stop a transfer?

For the seven tokens I could test this way, yes. They expose a pre-transfer check, `canTransfer(from, to, amount)`, the same check defined in ERC-7943 (uRWA), although none of the seven reports the final ERC-7943 interface ID. For each one, I asked it whether its largest holder may send 1 unit to an address it has never seen, then simulated that transfer with `eth_call`. The answer matched the outcome on 7 of 7: five said yes and the transfer went through, two said no and the transfer was refused with the error `CannotTransfer`.

Two receivables tokens (RCV) refused the same simulated transfer with `Unauthorized()`: only an authorised role can move them. A simulation is not a transaction: `eth_call` runs the transfer against the chain's state and throws the result away, so nobody's tokens moved.

Other tokens have allowlist views too, and I read them, but this check does not show what those views gate. For the seven, this is the token-level pattern from earlier in practice: the rule sits in the asset, and the asset says no before anything settles.

[IMAGE: receipt]
_The token's own answer next to what a transfer actually does: 7 of 7 agree_

## How do I know the count is right?

Each number above comes from a script and a saved file, and I checked the scanner in four ways.

- **Known answers first.** Before trusting it on Rayls, I ran the scanner on two Ethereum tokens with known designs. USDC (Circle's FiatToken, behind a proxy) came back with pause, blocklist, single owner, mint and burn, and upgradeable. WETH9, which has no admin functions at all, came back with nothing.
- **A second source.** 18 of the 56 Rayls tokens have verified source code on the explorer. For each one I rebuilt the list of controls from the published code and compared it with what the bytecode scan found: they agreed on 18 of 18.
- **Same block, same answer.** I ran the whole scan a second time, pinned to the same block. All 57 rows came back identical.
- **Proxies followed.** A token behind a proxy keeps its rules in another contract. The scanner follows EIP-1967 proxies, older OpenZeppelin proxies, beacon proxies, minimal clones and diamond proxies (EIP-2535) before it looks for controls.

## What does this count leave out?

The explorer listed 60 tokens. I left out 3 NFT collections and USD Rayls (USDr), the chain's gas token, which lives at a system address with no contract code, so its rules are in the chain software and a code scan cannot see them. That leaves 56. Two of the 56 had no holder to test from, so the transfer simulation covered 54.

A function in a contract is a capability, not proof of how it is used. This count shows which controls issuers built in. It does not show how often they are used, who holds the admin keys, or what the Private Networks and Sovereign ledgers do, since those are not public. The scan looks for 42 common control functions by name, so a control under an unusual name would be missed.

## Can I run the check myself?

Yes. The scripts and the saved results are at https://github.com/lokeshpradhan2525-create/rayls-compliance-receipts. Each one only reads from the chain:

```
python control_scan.py https://mainnet-rpc.rayls.com tokens_mainnet.json controls_mainnet.json
python transfer_sim.py https://mainnet-rpc.rayls.com https://explorer.rayls.com/api/v2 controls_mainnet.json transfer_sim_mainnet.json
python abi_crosscheck.py https://explorer.rayls.com/api/v2 controls_mainnet.json abi_crosscheck_mainnet.json
python summary.py .
```

The public RPC keeps old state only for a few hours, so a later run reads a newer block, where totals can change as new tokens appear.

## Quick answers

**Can a bank use a public DeFi pool directly?** It can, but then every rule has to be enforced off-chain, before and after. The cleaner route is a permissioned asset or a gated venue on top of public liquidity, as Aave Horizon does.

**What is ERC-3643?** A token standard (also called T-REX) where every transfer is checked against an identity registry and a separate compliance contract, which holds the `canTransfer` check. The 7 Rayls tokens above put a similar `canTransfer` check on the token itself, closer to ERC-7943 (uRWA).

**Does privacy conflict with compliance?** Not when someone accountable can still see everything. In Enygma Public, the auditor reads every shielded payment, and the public reads none of the details.

**Is Enygma Public live on mainnet?** Not yet. As of 6 December 2026 it runs on the Rayls testnet.

---

Learn more about Rayls: https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=lokesh2525
