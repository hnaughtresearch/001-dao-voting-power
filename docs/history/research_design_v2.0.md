# H Naught Research 001 — Research Design v2: Registry-First Methodology

Version 2 (draft for methodological review) · 2026-12-05 · H Naught Research

**Status.** This is a design document only. Writing it did not start a new collection, did not send any RPC or HyperSync queries, and did not change any existing dataset. Every figure in Section 1 was computed offline from files already on disk:

- `data/processed/*` from the last `validate` run (2026-11-23);
- the frame parquet files;
- `dao_candidates.json`;
- the Optimism supplement manifest.

`research_design.md` (v1 plus Amendments 1–4) stays the record of what was done. This document replaces its selection procedure (v1 Sections 3 and 8, Amendments 3 and 4 where they touch selection) once it is approved. The hypotheses (E1–E4) and the metric definitions of v1 are kept unless a section below changes them.

---

## 0. Summary of the revision

1. **Registry first.** Every contract found by the scan gets a documented status. Organisations are identified by evidence of shared authority, not by a shared voting token.
2. **No participation-based exclusion from the base.** Voter count, proposal count, age and pass rate stop being entry conditions for the registry and for the complete proposal and vote base. They are reported, and used only where a specific estimator needs them, with the reason written down.
3. **Authority replaces "executed at least once".** Whether a contract's votes bind anything is established from on-chain evidence: the executor's roles, assets and executed calls.
4. **Two kinds of concentration.** Exercised concentration (v1's primary object) depends mechanically on turnout. v2 adds eligible (delegated) concentration at each proposal's snapshot as a co-primary measure, so DAOs with one or two voters can be included without mistaking low turnout for a fact about the voting-power distribution.
5. **Mechanism verification needs source code.** Reproducing historical outcomes is necessary but not sufficient for the counterfactual analysis (H2). H2 additionally needs verified source code for every rule epoch.

Points from the audit request that this document does **not** adopt in full are flagged as **Disagreement** in Section 2.

---

## 1. Audit findings from the existing data

### 1.1 Funnel and where real DAOs were lost

| Step (v1 procedure) | Count |
| --- | --- |
| Contracts emitting Compound/OZ/Agora governor events (3 chains) | 884 (Ethereum 544, Arbitrum 279, Optimism 61) |
| … with ≥1 standard `ProposalCreated` before cutoff | 795 |
| … with ≥3 proposals (governor prefilter) | 400 |
| … of which token unresolved, so dropped from grouping | 101 |
| DAO groups after grouping by voting token | 234 |
| … ≥1 executed proposal | 207 |
| … ≥20 proposals created | 75 |
| … median votes per proposal ≥10 (main governor) | 25 |
| … span ≥365 days | 23 |
| Final (validate): Set A 17, Set B 1, unverified 1 | 19 |

Contracts by number of standard proposals created before the cutoff:

| Proposals | Ethereum | Arbitrum | Optimism | Total |
| --- | --- | --- | --- | --- |
| 0 | 37 | 41 | 11 | 89 |
| 1–2 | 222 | 126 | 27 | 375 |
| 3–19 | 215 | 86 | 19 | 320 |
| 20–99 | 56 | 23 | 2 | 81 |
| 100+ | 14 | 3 | 2 | 19 |

**Finding F1: selection on the outcome variable.** 50 token groups had ≥20 proposals and ≥1 executed proposal, and were removed **only** by the median-voters filter. Their medians range from 0 to 8.

| Median votes per proposal (groups with ≥20 proposals and ≥1 executed) | Groups |
| --- | --- |
| 0 | 3 |
| 1 | 19 |
| 2 | 4 |
| 3–4 | 11 |
| 5–9 | 13 |
| ≥10 | 25 |

Some of these are very active:
- arbitrum 0x5e60…9268: 2,385 proposals, 1,209 executed, median 1 voter;
- arbitrum 0x0fda…bc6: 147 proposals, 134 executed, median 1;
- optimism 0x448e…615: 159 proposals, 114 executed, median 1.

Few voters is the most extreme form of exercised concentration. A filter on voter count therefore removes exactly the high end of the variable under study, and any H1 or H3 estimate from the v1 sample is biased downward by construction. The audit is right on this point.

**Finding F2: the token filter also dropped real governors.** 101 governors with ≥3 proposals were never grouped because their voting token was not resolved. Example: ethereum 0xdec2…767 has 71 proposals, 50 executed, median 19 voters, and was excluded only because the token was unresolved. That is a reading failure, not a property of the DAO.

### 1.2 Control case: Origin Protocol

Public documentation gives the current on-chain governor (`0x1D3Fbd4d…`, holding proposer and executor roles on a 48-hour timelock), the voting-power source (xOGN, staked OGN) and the requirements (quorum 20%, simple majority). In our data:

| Governor | Voting-power source (`token()`) | Active | Proposals | Executed | Votes | Median votes per proposal |
| --- | --- | --- | --- | --- | --- | --- |
| 0x3cdd07c1… | 0x0c4576ca… (veOGV era) | 2022-09-23 → 2024-05-25 | 47 | 32 | 108 | 2 |
| 0x1d3fbd4d… | 0x63898b3b… (xOGN) | 2024-06-23 → 2026-10-19 | 122 | 103 | 190 | 1 |

Why v1 excluded Origin:
1. **Grouping.** The two governance eras have different voting-power contracts (OGV/veOGV, then the OGN/xOGN merge), so grouping by token split one organisation into two "DAOs". "Same token" can merge unrelated governors (F3). "Different token" can also split one organisation.
2. **Median-voters filter.** Both groups failed `median_votes ≥ 10` (2 and 1). This is the sole reason they were dropped. Both had ≥20 proposals, executed proposals and more than a year of activity.

How v2 treats Origin without a special rule:
- Both governors enter the contract registry (Section 4).
- They are linked to one organisation if the executor-authority graph connects them (Section 5, step E). This is to be verified: the docs name timelock `0x35918cDE…` for the current governor, and whether the veOGV governor handed authority to the same timelock is an on-chain fact we have not checked yet.
- The voting-power source is classified as a staking wrapper with time-weighted power. xOGN is not the governance asset. OGN is.
- Both governors meet the H1 estimator conditions (Section 6.3): ≥6 decided proposals, ≥1 voter with nonzero weight per proposal.
- Origin then appears as a DAO with very low turnout and extreme exercised concentration. Its eligible (delegated) concentration is reported next to it, so a reader can see whether one voter means one dominant holder or simply low turnout.

**Conflict-of-interest note.** Whenever a control case or a sampled DAO is one in which the researcher, or an organisation the researcher works for, votes or delegates, that must be disclosed in the publication. See open question Q9.

### 1.3 Defects found in the current pipeline

| ID | Defect | Evidence | Consequence |
| --- | --- | --- | --- |
| D1 | Typed Agora `ProposalCreated` events (Amendment 4) are not decoded | Optimism governor 0xcdf2… has `unparsed_logs = 150` = 76 + 74 typed events. 0x6e17… has 526. Views exist only for the 40 untyped proposals. The supplement scan itself completed (808 logs, full range). | Optimism is still incomplete; Amendment 4 had no effect. Likely cause: indexed event parameters, so the data layout differs from the signature-only assumption. This must be confirmed against the verified ABI (D-fix rule in Section 7.3), not guessed. |
| D2 | Stored contract tallies are wrong for struct-layout governors | `contract_tallies` disagrees with log sums on 1,002/1,002 proposals of 0x6f3e… (Nouns-style) and 80/80 of 0x2bbe…. These governors passed verification through the detected layout, but the stored field still holds the generic Bravo parse. | Any downstream use of stored tallies (H2, quorum margins) would be wrong. Tallies must be stored from the verified layout. |
| D3 | Election governors excluded wholesale | Arbitrum Security Council election governors: 6 decided rounds each, 174 and 162 median voters. Repeated (voter, round) pairs are expected there (one vote per candidate). | A whole mechanism class is missing from the registry and from the vote base. |
| D4 | One governor with tallies that do not reconcile | arbitrum 0xcfe4…aa0: log sums exceed contract tallies by about 0.6–1.5% on `for` and `against` in 45 proposals. | Unresolved. Candidate explanations: a counting extension that reduces or overrides recorded weight, vote events not in our signature set, or a custom counting module. Needs source code. |
| D5 | Rule changes over time not modelled | Contracts emit `Upgraded`, `QuorumNumeratorUpdated`, `VotingPeriodSet` and `ProposalThresholdSet` (seen on Optimism). Views are read at `latest`. | A single fitted rule per governor can be wrong for earlier periods, even when every historical outcome is reproduced. |
| D6 | Voter counts include zero-weight votes | `n_voters` counts addresses, whatever their weight. | Participation and concentration are both distorted. The size of the effect has not been measured yet: the 179 MB `votes.parquet` could not be transferred for this review and will be checked locally (Stage 0). |
| D7 | The frame covers one architecture family | Discovery uses Compound Alpha/Bravo, OZ Governor (incl. Agora) and Nouns-style signatures only. | Large on-chain DAOs on other architectures are invisible: Aragon Voting/TokenVoting (e.g. Lido, Curve), Aave Governance v2/v3, Maker/Sky Chief, and others. The 884 contracts are a frame of supported architectures, not of on-chain DAOs (Section 3). |

---

## 2. Critical assessment of the proposed changes

| # | Proposal | Position | Reasoning |
| --- | --- | --- | --- |
| 1 | Five-layer data architecture | **Agree, with one addition** | Add a layer 0: the immutable raw scan, with block ranges and file hashes. Every other layer must be re-derivable from layer 0 plus versioned code and config, which is what makes the base reproducible. Layers 1–5 are deterministic builds, never edited by hand. Manual judgments live in versioned evidence files (Section 4.4). |
| 2 | Voters, proposals, age and pass rate are not grounds to exclude a DAO from the base registry | **Agree** | F1 and F2 show the bias. The registry and the vote base must be complete within the frame. |
| 3 | These parameters may define analytic samples only with mathematical justification | **Agree, but most thresholds should disappear rather than be justified** | A threshold is needed only where an estimator is undefined or has no valid uncertainty statement. Elsewhere hierarchical models handle small DAOs: they shrink noisy DAO estimates instead of dropping them (Section 6.3). Remaining thresholds are derived, not chosen (e.g. ≥6 proposals for a distribution-free 95% CI of a DAO median). |
| 4 | Do not classify a contract as test or irrelevant only because few people participate | **Agree** | But a positive alternative is needed, or thousands of throwaway governors enter pooled statistics. v2 classifies by **authority evidence**: does the executor own, administer or hold anything? A contract with no authority evidence is labelled `authority_unverified`, not `test`. It stays in the registry and in the vote base. |
| 5 | Same token is not sufficient proof of the same DAO | **Agree, and extend it** | A different token is not proof of a different DAO either (Origin). Membership is decided by an evidence graph centred on the executor (Section 5). |
| 6 | Separate organisation, governance token, voting-power source and contract authority | **Agree** | These are four different objects. They often coincide, but not always: Origin has OGN as asset and xOGN as voting source; Nouns has an NFT as source; satellites point at the OP token with no authority. |
| 7 | Check all 884 contracts, including undefined-token, prefilter-failed, nonstandard, historical, election and specialised ones | **Agree on status for all; disagree with uniform manual review** | Hand review of 884 contracts is costly and not reproducible. v2 assigns every contract a status by deterministic rules from on-chain evidence (Section 5). Manual review covers only contracts that (a) have authority evidence and (b) end up with an unresolved organisation or voting-power source. Every manual decision is a versioned evidence record with a public source. |
| 8 | Keep three chains | **Agree** | Section 3 states what this does to generalisability. |
| 9 | Outcome fit is not sufficient proof of the mechanism for counterfactuals | **Agree** | H2 requires source-verified counting and quorum code for the rule epoch of each proposal (verification level V4, Section 7). |
| 10 | Include DAOs with one or two voters in concentration analyses | **Agree, with a methodological condition** | With n voters, HHI ≥ 1/n and N_eff ≤ n mechanically. For n = 1 exercised concentration is 1 regardless of how voting power is distributed. Exercised concentration alone would then mostly measure turnout. v2 therefore (a) reports turnout next to every figure, (b) reports sole-voter proposals as their own category, and (c) adds eligible concentration from delegated voting power at the snapshot as a co-primary measure (Section 6.2). Without (c), including low-turnout DAOs would create the opposite bias to the one it removes. |
| 11 | Pool all identified DAOs | **Disagreement on the default estimand** | A population of mostly tiny governors would dominate any unweighted pooled statistic. The question "how concentrated is DAO voting power" has at least two legitimate estimands: per organisation (unweighted) and per unit of governed value (weighted by the executor's assets or authority). Both are reported, and the researcher chooses which is headline (Q2). |

---

## 3. Population, frame and boundaries

### 3.1 Target population

Organisations whose decisions are made by on-chain, weight-based voting (fungible token, NFT, stake or escrow) on Ethereum, Arbitrum One or OP Mainnet, where the vote result is binding: it executes, or authorises execution, through a contract that holds assets or privileged roles. Off-chain voting (Snapshot) followed by multisig execution is outside the population. That is a definitional choice, stated in the publication.

### 3.2 Accessible frame (current)

Contracts on the three chains emitting at least one of the supported governor event signatures, scanned over the full chain history up to the frozen scan height. Currently supported:

| Family | Events | Status |
| --- | --- | --- |
| Compound Alpha | `ProposalCreated` (standard), `VoteCast(address,uint256,bool,uint256)` | supported |
| Compound Bravo and forks | standard `ProposalCreated`, `VoteCast`, struct-layout tallies | supported |
| OpenZeppelin Governor (incl. fractional, params) | standard + `VoteCastWithParams` | supported |
| Agora (Optimism) | 4 `ProposalCreated` variants | scanned; typed variants **not yet decoded** (D1) |
| Nouns-style | standard events, custom state machine | supported |
| OZ election (n-winners, threshold) | `VoteCastWithParams` with candidate params | scanned; **mechanism not modelled** (D3) |

### 3.3 Known gaps of the frame

Missing architectures are not a reason to stop, but they bound the claims:

- **Aragon Voting (v1) and Aragon OSx TokenVoting**: different events (`StartVote` / `CastVote`, `ProposalCreated` with a different layout, `VoteCast` on plugins).
- **Aave Governance v2** (`VoteEmitted`) and **v3**: cross-chain voting machines, with Ethereum and L2 voting portals.
- **Maker / Sky Chief**: continuous approval voting with no proposals in the Governor sense. Even if covered, it needs a separate estimand.
- Custom governors with renamed events, and Snapshot X or other storage-proof voting.

### 3.4 How missing architectures and contracts are found

Three complementary methods, none relying only on our own signature list:

1. **External recall check.** Take public reference lists available at no cost: governance aggregators' public DAO lists, protocol documentation, DeFi TVL rankings. Record the voting contract of each listed organisation on the three chains, then measure recall = share found in the frame. Every miss is classified by architecture. The reference lists and access dates are versioned.
2. **Executor-side discovery.** For executors (timelocks, Safes with Zodiac modules, Aragon agents) that control large assets, identify which contract can make them act. If that contract is not in the frame, record its architecture.
3. **Unknown-event profiling.** For contracts that emit our vote events but no recognised `ProposalCreated` (88 such contracts), take the topic0 profile (as with `hn inspect`) and label it against public event-signature databases.

Architectures added later go through the same verification ladder (Section 7).

### 3.5 Fixed time boundaries

- **Cutoff:** `2026-11-01T00:00:00Z` (unchanged).
- **Per-chain cutoff block:** the last block with timestamp < cutoff, computed once and stored in the registry metadata. It replaces filtering by `created_ts` alone.
- **Observation end block:** the frozen `scan_height` of each chain (Ethereum, Arbitrum and Optimism values are in the manifests; Optimism 159,862,602), and the same for every supplement.
- **Inclusion rule:** a proposal is in the base if its creation block ≤ cutoff block. Votes are included up to the observation end block. A proposal whose voting period ends after the observation end gets the status `open_at_observation_end`. It stays in the base but not in decided-proposal analyses.
- **Contract reads:** state, tallies and quorum views are read at a stated block. The block is the observation end where historical getters exist, and must be identical for all contracts on a chain. Reads at `latest` (current practice) are replaced, because `latest` moves and can cross implementation upgrades (D5).

---

## 4. Data architecture

### 4.0 Layer 0: raw scan (immutable)

HyperSync pages under `data/raw/hypersync/<chain>/events*/` plus manifests: frozen height, half-open ranges, SHA-256 per file. Never edited. Supplements are new folders with their own manifests.

### 4.1 Layer 1: `governor_registry` (one row per discovered contract)

| Field | Meaning |
| --- | --- |
| `chain`, `address` | key |
| `first_block`, `last_block`, `first_ts`, `last_ts` | activity span in the frame |
| `event_profile` | counts by topic0 (all events of the contract, from `inspect`-style profiling) |
| `mechanism_family` | `compound_alpha`, `bravo`, `bravo_fork`, `oz`, `agora`, `nouns`, `oz_election`, `unrecognized` |
| `counting_mode` | raw `COUNTING_MODE()` string, if any |
| `mechanism_class` | `proposal_binary`, `proposal_module`, `election`, `unknown` |
| `vp_source` | address returned by the voting-power getter (`token()`, `comp()`, …) or inferred |
| `vp_source_kind` | `erc20_votes`, `erc721_votes`, `staking_wrapper`, `escrow`, `aggregator`, `unknown` |
| `governance_asset` | underlying asset if `vp_source` is a wrapper; else = `vp_source` |
| `executor` | timelock / executor address, or the governor itself |
| `authority_status` | `binding_verified`, `custody_only`, `no_authority_evidence`, `not_checked` |
| `source_verified` | verified source available (Sourcify / explorer) per implementation |
| `implementations` | list of (implementation address, from_block, to_block) for proxies |
| `rule_epochs` | list of (from_block, to_block, parameters, source hash) |
| `n_proposals`, `n_decided`, `n_votes`, `n_voters_nonzero` | descriptive only, never used for exclusion |
| `identification_status` | see Section 6.1 |
| `dao_id` | link to `dao_registry` or null |
| `exclusion_reason` | only for statuses that exclude from a given analytic sample, never from the registry |
| `evidence_ids` | links to evidence records |

### 4.2 Layer 2: `dao_registry` (one row per organisation)

| Field | Meaning |
| --- | --- |
| `dao_id` | stable internal id, not a token address (tokens change, e.g. Origin) |
| `name` | public name, with its source |
| `chains` | chains where its contracts live |
| `governors` | linked governor ids with role: `main`, `historical`, `satellite_linked`, `election`, `module` |
| `executors` | executor addresses |
| `vp_sources`, `governance_assets` | per era |
| `eras` | ordered governance eras: (governor, vp_source, from_block, to_block, transition evidence) |
| `authority_status` | strongest status across its executors |
| `identification_confidence` | `onchain_linked`, `onchain_plus_documented`, `documented_only` |
| `evidence_ids` | links |

### 4.3 Layer 3: proposal and vote base

`proposals`, one row per proposal in the frame:
- chain, governor, proposal id, variant, voting module, proposal type;
- creation block and timestamp, start and end;
- state at the read block, status (`decided`, `canceled`, `open_at_observation_end`, `unreadable`);
- contract tallies **from the verified reading method** (fix of D2);
- quorum value and rule epoch id.

`votes`, one row per vote event:
- chain, governor, proposal id, voter, support, weight;
- params flag, block, tx, log index, event type;
- for elections, the candidate.

Raw vote rows are never collapsed. Repeated votes stay as separate rows. How they are aggregated is a documented, mechanism-specific rule in layer 4.

Planned additions:
- `delegations`, the delegated voting-power history per `vp_source` (DelegateVotesChanged and equivalents), for eligible concentration;
- `executor_events`: role, ownership and asset events of each executor, for authority.

### 4.4 Layer 4: verification

Per proposal, per governor and per rule epoch: verification level reached (V0–V4, Section 7.1), with failure reasons. Manual decisions go in `config/evidence/*.csv`. Each row records:
- subject;
- claim;
- source URL or tx hash;
- access date;
- reviewer pseudonym.

Code only reads these files.

### 4.5 Layer 5: analytic samples

Each sample is defined in code (`samples.py` plus a YAML spec) as filters over layers 1–4, with the justification written next to each condition. Changing a sample never changes layers 0–4.

---

## 5. Identification algorithm for all discovered contracts

Deterministic, run over every contract in the registry. Each step writes evidence records. Steps marked [new data] need additional free HyperSync or RPC queries in implementation (not now).

**A. Mechanism.** From the event profile and, where available, `COUNTING_MODE()` and getters:
- assign `mechanism_family` and `mechanism_class`;
- contracts with vote events but no recognised `ProposalCreated` → `unrecognized` and queued for signature labelling (3.4.3);
- elections → `election`;
- Agora module proposals → `proposal_module`.

**B. Voting-power source.**
1. Getter cascade (`token()`, `comp()`, … as now).
2. If no getter works: inference from delegation events of voters, as in `resolve.py`, which requires 8/8 weight matches at snapshot. This rule stays strict, since a wrong source corrupts every downstream number.
3. Classify `vp_source_kind`:
   - ERC-165 `supportsInterface` for ERC-721;
   - `decimals()`;
   - wrapper getters (`asset()`, `underlying()`, `token()` on the source itself);
   - verified source contract names.

   [new data: a few `eth_call` per contract]

**C. Governance asset.** For wrappers, follow to the underlying asset. Origin: xOGN → OGN.

**D. Executor and authority.** [new data, free HyperSync topic filters]
1. Executor = `timelock()` / `executor()` getter, or the governor itself.
2. Authority evidence:
   - **E1 acting:** executed proposals whose calls target contracts other than the governor or executor. Calldata is available from `ProposalCreated` (standard variants) or the executor's `ExecuteTransaction` / `CallExecuted` events.
   - **E2 control:** events naming the executor as new owner, admin or role holder anywhere on the chain: `OwnershipTransferred` (topic2), `RoleGranted` (topic2), Compound-timelock `NewAdmin`, proxy `AdminChanged`.
   - **E3 custody:** assets held by the executor at the cutoff block, from ERC-20 `Transfer` logs to and from it and native-balance reads at one block.
3. Status:
   - E1 with external effect, or E2 → `binding_verified`;
   - E3 only → `custody_only`;
   - none → `no_authority_evidence`.

   "Test contract" is never inferred. At most, a contract with `no_authority_evidence` whose proposals and votes all come from its deployer is described as such, with the evidence.

**E. Organisation clustering.** A graph over governors. Edges:

| Edge | Strength |
| --- | --- |
| Shared executor | strong |
| Authority hand-over: governor A executed a proposal granting governor B, or B's executor, the proposer or admin role on A's executor, or transferring assets to it | strong |
| Same `vp_source` **and** an authority edge to the same organisation | strong |
| Documentation names the contract as the organisation's governor | strong if from the organisation's own docs or repository |
| Same `vp_source` only | weak, never sufficient |
| Same deployer | weak, never sufficient |

Clusters = connected components over strong edges. A governor whose only link to a cluster is a weak edge gets the role `satellite_unlinked` and its own `dao_id` with `authority_status` as found. It is not merged and not deleted. This replaces Amendment 3's median-based satellite rule. The Optimism satellites (0x6e17…, 0xdaaa…) would remain separate entries, not members of the Optimism Collective, unless an authority edge links them.

**F. Naming.** Public names only, from the organisation's docs, repository, ENS reverse records of the executor, explorer-verified contract names, or governance aggregators. Unnamed clusters are listed by executor address.

**G. Status assignment** (Section 6.1).

**H. Manual review queue**, deterministic: clusters with `binding_verified` authority and any of:
- unresolved `vp_source`;
- conflicting strong edges;
- `unrecognized` mechanism;
- a missing name.

Output is an evidence record. The queue size is reported.

---

## 6. Criteria: classification, inclusion, exclusion

### 6.1 Registry statuses (every contract gets exactly one)

| Status | Meaning |
| --- | --- |
| `identified` | mechanism, `vp_source`, executor and organisation all resolved |
| `identified_unnamed` | resolved on-chain, no public name |
| `vp_source_unresolved` | no getter, inference failed |
| `mechanism_unrecognized` | events in frame but layout or mechanism unknown |
| `no_proposals` | contract emitted supported events but no proposal before cutoff (89 contracts) |
| `out_of_frame_mechanism` | e.g. pure election tooling without weights |

None of these removes a contract from the registry. Statuses only determine which analytic samples can use it.

### 6.2 Measures (changes to v1 Section 5)

- **Exercised concentration (v1 E1).** Weights of votes cast on a proposal, with zero-weight votes excluded from n and from the metrics (D6). Reported with n, turnout and sole-voter flag.
- **Eligible concentration (new, co-primary).** Delegated voting power of all delegates at the proposal snapshot, from the `delegations` table. Same metrics: N_eff, top-k, MMC, Gini. This is independent of turnout and is what lets low-turnout DAOs be compared fairly.
- **Turnout** = cast weight / total delegated weight at the snapshot.

### 6.3 Analytic samples and the reasoning behind each condition

| Sample | Condition | Justification |
| --- | --- | --- |
| H1 proposal-level (exercised) | decided proposal, votes verified (≥V2), ≥1 voter with weight > 0 | Metrics are undefined with no positive weight. No other condition. |
| H1 DAO-level summary | ≥6 decided proposals in the period summarised | Distribution-free CI for a median: P(median outside [min, max] of m draws) = 2·0.5^m ≤ 0.05 ⇔ m ≥ 6. With fewer, the DAO is shown with its values but no CI. |
| H1 pooled / H3 trends | all H1 proposal-level rows; multilevel model (DAO random effects) | Small DAOs are shrunk toward the pooled mean instead of being dropped. No minimum size is needed for unbiasedness under the model. |
| H1 eligible | `vp_source` resolved and delegation history complete (V1 for `delegations`) | Required for the quantity to exist. |
| H2 counterfactual | proposal-binary mechanism, verification ≥V4 for the proposal's rule epoch, standard (non-module) proposal | Only source-verified rules give valid counterfactuals (agreement with audit point 9). |
| H4 persistence | ≥2 periods, each with ≥6 decided proposals | Same median-CI argument per period. Rank statistics need the same addresses observed in both. |
| Authority strata | all samples split by `authority_status` | Not a filter. The headline (Q2) states which stratum or weighting is primary. |

The v1 filters (≥3 proposals per contract, ≥20 per DAO, median ≥10 voters, ≥365 days, ≥1 executed) are **removed** as base conditions. They may appear only as labelled sensitivity analyses ("v1 sample"), so readers can see how much they changed results.

---

## 7. Verification revision

### 7.1 Verification ladder (separates votes from mechanism)

| Level | Requirement |
| --- | --- |
| V0 decoded | every log of the contract decodes. No `_unparsed` rows. Layouts confirmed against the verified ABI where it exists. |
| V1 complete | main scan and every supplement cover `[0, observation end]` without gaps |
| V2 votes verified | per decided proposal, summed weights equal the contract tallies read by a method fixed per governor (getter or verified struct layout). Stored tallies come from that method (D2). |
| V3 mechanism source-verified | counting, quorum and state code of each implementation in force is verified source, and the extracted rule matches it |
| V4 outcome-verified | the V3 rule reproduces every decided outcome in the epoch |

H1, H3 and H4 need V2. H2 needs V4. Governors reaching V2 but not V3 or V4 are reported as "votes verified, mechanism unverified". This replaces the A/B labels with something more precise.

### 7.2 Points from the audit request, item by item

1. **Prefilters that wrongly exclude.** All removed from the base (6.3). The audit's case is proven by F1 and F2.
2. **Token and voting-power source.** Getter first. Inference only with 8/8 weight checks at snapshot. Classification of the source kind (5.B). Unresolved stays a status, not an exclusion.
3. **ABI and source confirmation.** Verified source is fetched from Sourcify, which is free with no account. A block explorer API is the fallback; Etherscan v2 is free with a free account key, no card. Decoders take event layouts, including `indexed` flags, from the verified ABI. Unverified contracts keep data-driven decoding, are marked `abi_unverified`, and cannot reach V3.
4. **Stored tallies after struct layout.** Fix D2. Add a test asserting stored tallies equal log sums for every V2 proposal.
5. **Historical rule changes.** Rule epochs are built from:
   - `Upgraded` (proxy implementation changes);
   - `QuorumNumeratorUpdated`, `VotingPeriodSet`, `VotingDelaySet`, `ProposalThresholdSet`, `TimelockChange`;
   - Agora `ProposalTypeSet` and configurator changes;
   - Compound-timelock `NewDelay` / `NewAdmin`.

   Every proposal carries its epoch id. V3 and V4 are evaluated per epoch.
6. **Quorum model ambiguity.** The quorum getter must be the one the verified source calls in `_quorumReached` for that epoch. Fitting by outcomes becomes a consistency check, not a selection method. If the source is unavailable, quorum is reported as "fitted, unverified" and H2 is not run.
7. **Votes vs decision mechanism.** Separated by the ladder (7.1).
8. **Zero weights, repeated votes, nonstandard counting.**
   - Zero weights: kept in `votes`, excluded from n and metrics, counted separately.
   - Repeated votes: legitimate under fractional voting (partial votes by one voter), elections (one vote per candidate) and some module votes. Aggregation is per mechanism: sum per voter for fractional, per candidate for elections. A repeated vote anywhere else is a verification failure.
   - Nonstandard counting: modules, elections and overrides get a mechanism-specific tally reconciliation. D4 stays open until its source is read.

### 7.3 Rule for future decoder changes (from D1)

No new event layout is added from a signature alone. It is added only with:
- the verified ABI, or a decoded sample log checked by hand against an explorer;
- a unit test built from that real log;
- a check that `unparsed_logs = 0` for the affected governors after re-validation.

---

## 8. Completion criteria per stage

| Stage | Done when |
| --- | --- |
| S0 Baseline freeze | Current `data/processed` and `results/collection` are tagged (`v1-baseline`). Zero-weight and repeated-vote counts measured locally from `votes.parquet`. Defects D1–D7 have issue entries. |
| S1 Registry build (offline) | All 884 contracts have a registry row with mechanism family/class, `vp_source` if already known, and a status. Counts per status sum to 884. Built only from layer 0 and existing reads. |
| S2 Decoding and coverage | D1 and D2 fixed. Every registry contract at V0 and V1, or with a stated reason. `unparsed_logs = 0` except contracts with status `mechanism_unrecognized`. |
| S3 Voting-power source and executor | Every contract with ≥1 proposal has a `vp_source` and an executor, or the status `vp_source_unresolved` with the attempts recorded. |
| S4 Authority and organisation | Authority status for every contract with an executor. Clusters built. Manual queue processed, every decision an evidence record. Origin passes through this stage with no special handling, and its result is shown as the worked example. |
| S5 Vote base complete | `proposals` and `votes` cover every registry contract with a supported mechanism. Read block fixed per chain. V2 reported for all. |
| S6 Delegation base | `delegations` complete for every resolved `vp_source` (V1 coverage). Eligible concentration computable. |
| S7 Mechanism verification | Rule epochs built. V3 and V4 evaluated. H2 sample frozen. |
| S8 Frame recall audit | Recall against external lists computed and published, misses classified by architecture. Decision recorded on whether to add architectures (Q1). |
| S9 Analytic samples frozen | Sample specs tagged before any hypothesis metric is computed on them. |

Each stage ends with a git tag and a short report (counts, failures, reasons).

---

## 9. Reuse of existing data and code

| Component | Decision | Notes |
| --- | --- | --- |
| Raw HyperSync scans and supplements (layer 0) | **Reuse as is** | Complete for the supported topics over full history. Hashes in manifests. |
| `rpc.py`, `hs.py` (scan, supplement, `inspect`) | Reuse | `inspect` becomes the event-profile step of the registry. |
| `decode.py` | Reuse, modify | Fix D1. ABI-driven layouts, including indexed flags. |
| `select.py` | Replace | Its prefilters and token grouping are what v2 removes. The per-contract summary is reused as registry input. |
| `resolve.py` | Reuse | Strict 8/8 verification kept. Its output becomes `vp_source` evidence. |
| `views.py` | Reuse, modify | Read at a fixed block, not `latest`. Add executor and source-kind getters. |
| `collect.py` | Reuse | Per-governor split and resumable reads. Scope changes from "DAOs passing prefilters" to "all registry contracts with supported mechanism". |
| `validate.py` | Split | Tally reconciliation and layout detection → V2. Outcome fitting → consistency check under V4. The satellite rule and set A/B logic are replaced. |
| `outcome.py` | Reuse under V3/V4 | Rules confirmed against source per epoch. |
| `interim/*/views.jsonl.gz` for the 41 governors already read | Reuse where the read block and method stay valid | Reads at `latest` are kept as provenance. Re-read at the fixed block happens in S5. |
| `token_overrides.csv`, `binding_exceptions.csv` | Reuse as evidence records | Moved under `config/evidence/`. |
| `validation_*.csv`, `daos_final.csv` | Keep as the v1 baseline | Used for the "v1 sample" sensitivity comparison. |
| Tests (21) | Keep. Add tests per defect fix | |

---

## 10. Phased implementation plan (not started)

1. **S0** Baseline tag and local measurements: zero-weight votes, repeated votes per mechanism. No network.
2. **S1** Registry from layer 0: event profiles of all 884 contracts from raw pages (no new queries for the supported topics), status assignment.
3. **S2** Decoder fixes (D1, D2) from verified ABIs. Re-validate the affected governors only.
4. **S3–S4** Executor, voting-power source kind and authority evidence [free HyperSync topic queries + about 10 `eth_call` per contract]. Organisation clustering. Manual queue.
5. **S5** Collection extended to all registry contracts with a supported mechanism. Reads at the fixed block per chain.
6. **S6** Delegation history per resolved voting-power source [free HyperSync].
7. **S7** Source retrieval (Sourcify), rule epochs, V3 and V4.
8. **S8** Recall audit against external lists. Decide on added architectures.
9. **S9** Freeze samples. Then the metrics module, as in v1's plan.

**Costs.** All steps use free services: HyperSync (free token), public RPC, Sourcify, and optionally a block-explorer API with a free account key. No paid service is needed. If a public RPC cannot serve reads at a fixed historical block (archive state), that will be stated before the step, together with free alternatives (other public endpoints with archive access, or reads at the observation-end block only). No payment will be requested.

---

## 11. Open methodological questions for the researcher

1. **Q1 Architecture scope.** Extend the frame to Aragon (Voting, OSx TokenVoting) and Aave Governance in this project? Or publish on the Governor family with the measured recall gap? Extending increases coverage of large DAOs (e.g. Lido, Curve, Aave) but adds two new verification ladders.
2. **Q2 Headline estimand.** Per organisation (unweighted), per unit of governed value (weighted by executor assets), or both with one designated primary?
3. **Q3 Authority stratum for the headline.** Should `no_authority_evidence` contracts count in headline figures, or be reported only as a separate stratum?
4. **Q4 Elections.** Include election governors in H1 (per-round exercised concentration) as a separate mechanism stratum, or keep them out of scope with a documented reason?
5. **Q5 Module proposals.** Keep Agora module proposals in H1/H3 (concentration of who voted) but out of H2, as now? Or exclude them from H1 too, because approval votes split weight across options?
6. **Q6 Multi-chain organisations.** An organisation with governors on two chains (e.g. L1 timelock plus L2 governor): one `dao_id` with chain-specific eras, or separate entries? v2 assumes one `dao_id`.
7. **Q7 Eligible concentration as co-primary.** Accept the added collection (`delegations`) in this project? Without it, including low-turnout DAOs is hard to interpret (Section 2, item 10).
8. **Q8 Fixed read block.** Choose between reading all views at the observation-end block (needs historical state, which some public RPCs do not serve) and reading at `latest` with recorded block numbers and an upgrade check.
9. **Q9 Conflicts of interest.** Disclosure wording when the researcher, or an organisation the researcher works for, votes or delegates in sampled DAOs, including control cases.
10. **Q10 Naming in publication.** Name all organisations, or name only those with `identification_confidence` ≥ `onchain_plus_documented`?
11. **Q11 Period unit for DAO-level summaries.** Calendar year, or rolling windows sized to reach ≥6 decided proposals?

*End of v2 draft. Implementation waits for approval of Sections 2, 5, 6 and the answers to Q1–Q11.*
