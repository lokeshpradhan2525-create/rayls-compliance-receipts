# Sources (all re-read in a browser on 6 Dec 2026)

- Rayls docs, architecture: https://docs.rayls.com/docs/rayls-high-level-architecture
  three layers: Sovereign (private, one institution), Private Network (permissioned), Public Chain (permissionless).
  Enygma Sovereign + Enygma Public; Groth16 proofs, ML-KEM-768; "one designated party can read every transaction".
  Enygma Public "live on testnet at enygma-testnet.rayls.com".
- Rayls docs, Who sees what in Enygma Public: https://docs.rayls.com/docs/enygma-public-who-sees-what
  "shields payments from the public, not from the auditor"; auditor reads every shielded tx, can't spend, can't freeze;
  no Enygma Public contract can freeze, pause or block; on the testnet, Rayls is the auditor.
- Rayls docs, Freezing participants: https://docs.rayls.com/docs/freezing-participants
  Private Network operator sets status FROZEN; frozen participant can't send messages/tokens/Enygma transfers; nothing moved or burned.
- Aave Horizon docs: https://aave.com/docs/aave-v3/horizon
  licensed separate instance forked from V3.3; RWA collateral permissioned (issuer allowlist), stablecoin pools (USDC, RLUSD, GHO) permissionless;
  "Compliance is enforced at the asset level by the RWA token's native smart contract"; aTokens non-transferable.
- ERC-3643 (T-REX): https://eips.ethereum.org/EIPS/eip-3643 ; Final. Token transfer requires isVerified (identity registry) and canTransfer on the separate Compliance contract.
- Chainlink ACE: https://chain.link/automated-compliance-engine ; announced 30 June 2025 with Apex Group, GLEIF, ERC-3643 Association; policy manager, identity (CCID).
- FATF 7th targeted update (July 2026): https://www.fatf-gafi.org/en/news/targeted-updated-va-vasps-2026.html
  news page dated 16 July 2026: 83% of surveyed jurisdictions passed Travel Rule legislation, up from 73% in 2025;
  DeFi "may represent an increasingly significant gap" as regulated entities expand their engagement with DeFi.
  (A jurisdiction count is not on the news page, so the article gives only the percentages.)
- ERC-7943 (uRWA): https://eips.ethereum.org/EIPS/eip-7943 ; Final. canTransfer / canSend / canReceive, forcedTransfer,
  getFrozenTokens / setFrozenTokens on the token itself; fungible interface ID 0x3edbb4c4.
  The 7 canTransfer tokens on Rayls mainnet have these functions, but supportsInterface(0x3edbb4c4) returned false on all 7,
  so the article calls them "the same check defined in ERC-7943", not ERC-7943 compliant.
- Rayls public RPC keeps historical state for roughly 15,000 blocks (tested 6 Dec 2026: older blocks return "state ... is pruned").
