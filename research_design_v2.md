# H Naught Research 001 — Research Design v2: Registry-First Methodology

Version 2.1 · 2026-12-05 · H Naught Research

**Status.** The researcher approved the architecture and the registry-first approach, with the decisions and amendments recorded below. Implementation is authorised for S0 (baseline freeze) and S1 (registry from data already on disk) only. Both stages are offline: no RPC, no HyperSync, no network collection.

`research_design.md` (v1 plus Amendments 1–4) remains the record of what was done under v1. This document replaces the v1 selection procedure (v1 Sections 3 and 8, and the selection parts of Amendments 3 and 4). The v1 estimands E1–E4 and their metric definitions stand unless changed below.

## Change history

| Version | Date | Change |
| --- | --- | --- |
| 2.0 | 2026-12-05 | First draft for review. The text is kept in `docs/history/research_design_v2.0.md`. |
| 2.1 | 2026-12-05 | Researcher decisions on Q1–Q11 recorded (Section 12). Amendments M1–M11 applied, mapped below. One factual correction (C1). |

**Amendments applied in 2.1** (numbering follows the review):

| # | Amendment | Where |
| --- | --- | --- |
| M1 | Including single-voter DAOs is not a reverse selection bias in itself. Exercised and eligible concentration measure different things. Turnout and sole-voter proposals are tracked separately. No such DAO is excluded. | 2 (item 10), 6.2 |
| M2 | The six-proposal minimum for H1/H4 is removed. The order-statistic CI for a median assumes independent draws, which governance proposals are not. Descriptive figures are computed for every observation where the metric is mathematically defined. | 6.3 |
| M3 | Multilevel models are a possible method after the descriptive analysis. No claim that they remove bias or make estimates unbiased. | 2 (item 3), 6.4 |
| M4 | In organisation clustering, a shared executor, an asset transfer or a transitive link does not by itself prove membership. Each link stores type, period, evidence and confidence. | 5.E |
| M5 | Authority must have been valid at the time, and executable through the governance mechanism under study. An external call or a holding is not enough on its own. | 5.D |
| M6 | An 8/8 weight match is supporting evidence for a voting-power source, never sufficient. The current `resolve.py` was audited. | 5.B, 1.4 |
| M7 | Verifying eligible voting power requires reconciliation of reconstructed values against contract state, not only event completeness. | 7.1, 7.4 |
| M8 | V2 also checks event-identifier uniqueness, address attribution, the distribution of votes across options, and the aggregation mechanism. | 7.1 |
| M9 | New metrics: solo quorum rate, quorum dependency, quorum coverage, minimum quorum coalition, minimum winning coalition. | 6.2 |
| M10 | A preliminary architecture recall audit runs before any large expansion of the collector. The current signature list is not treated as full coverage. | 3.4, 10 |
| M11 | Report consistency checked: 88 vs 89 contracts, and which of the 50 median-excluded groups would have passed the other filters. | 1.1 |

**C1 (correction to 2.0).** Version 2.0 said 50 groups were removed "only" by the median-voters filter. That was wrong. 50 groups had ≥20 proposals, ≥1 executed proposal and a median below 10. Of these:
- **36** pass every other v1 filter, so the median filter is the sole reason for their exclusion;
- 14 also fail the 365-day span.

Across all groups (not only those with ≥20 proposals), the median filter is the sole failed filter for 36 groups, covering 55 contracts (S1 provenance, Section 1.1).

---

## 0. Summary

1. **Registry first.** Every contract found by the scan gets a documented status and provenance. Organisations are identified by evidence that is typed, dated and graded, not by a shared voting token.
2. **No participation-based exclusion.** Voter count, proposal count, age and pass rate are reported. They never remove an organisation from the registry or the base.
3. **Authority is evidenced, not assumed.** It must have been valid at the time, and the decisions must have been executable through the mechanism studied.
4. **Exercised and eligible concentration are separate objects.** Both are measured. Turnout and sole-voter proposals are tracked.
5. **Votes and mechanisms are verified separately.** Counterfactual analysis (H2) needs source-verified rules for each rule epoch.
6. **Coverage is measured, not assumed.** Aragon and Aave Governance come into scope. Maker/Sky continuous voting is handled as a separate mechanism family. Other architectures are classified after the recall audit.

---

## 1. Audit findings from the existing data

### 1.1 Funnel, and where real DAOs were lost

| Step (v1 procedure) | Count |
| --- | --- |
| Contracts emitting Compound/OZ/Agora governor events (3 chains) | 884 (Ethereum 544, Arbitrum 279, Optimism 61) |
| … with ≥1 standard `ProposalCreated` before cutoff | 795 |
| … with ≥3 proposals (governor prefilter, token read only for these) | 400 |
| … token unresolved, so never grouped | 101 |
| DAO groups after grouping by voting token | 234 |
| … ≥1 executed | 207 |
| … ≥20 created | 75 |
| … median votes per proposal ≥10 | 25 |
| … span ≥365 days | 23 |
| validate: Set A 17, Set B 1, unverified 1 | 19 |

**v1 stage at which each of the 884 contracts stopped** (S1 provenance, reproduced from the v1 outputs):

| v1 stage | Contracts |
| --- | --- |
| Frame: <3 proposals or no votes (token never read) | 395 |
| Frame: votes but no recognised `ProposalCreated` before cutoff | 88 |
| Frame: no proposals and no votes before cutoff | 1 |
| Token unresolved | 101 |
| Group prefilters | 258 |
| … of which the median filter was the **only** failed filter | 55 contracts, 36 groups |
| Validate: election, satellite, DAO excluded or unverified | 15 |
| Included (Set A 25 contracts, Set B 1) | 26 |

**M11, check 1: 88 versus 89.** Both figures are correct and count different things.
- 89 contracts have zero standard proposals created before the cutoff.
- 88 of them have votes. That is the v1 "nonstandard" list: votes but no recognised `ProposalCreated` before the cutoff.
- The 89th (ethereum 0xaae7…80fe) has neither proposals nor votes before the cutoff. It is in the frame only because of other events.

S1 adds a stricter split: contracts with no `ProposalCreated` at any time versus contracts with proposals only after the cutoff (`s1_checks.csv`).

**M11, check 2: the 50 groups.** See C1 above. 36 of the 50 pass every other v1 filter, and 14 also fail the span filter.

**Optimism illustrates F1 and D1 together.** The Optimism Collective group was excluded at validate as "span 288 days". The cause was not a short history: typed proposals from 2024 onwards were never decoded (D1), so the observed history ended in November 2023.

### 1.2 Control case: Origin Protocol

| Governor | Voting-power source (`token()`) | Active | Proposals | Executed | Votes | Median votes per proposal |
| --- | --- | --- | --- | --- | --- | --- |
| 0x3cdd07c1… | 0x0c4576ca… (veOGV era) | 2022-09-23 → 2024-05-25 | 47 | 32 | 108 | 2 |
| 0x1d3fbd4d… | 0x63898b3b… (xOGN) | 2024-06-23 → 2026-10-19 | 122 | 103 | 190 | 1 |

v1 excluded Origin in two ways:
- Grouping by token split it into two "DAOs".
- Both groups failed only the median-votes filter.

Under v2 no rule is specific to Origin:
- Both governors are registered.
- Whether they form one organisation is decided by typed, dated evidence links (5.E).
- Both enter H1 with their turnout and sole-voter shares reported.

### 1.3 Defect register (D1–D11)

The register is kept in `docs/defects_register.md`, with status, evidence and the fix stage for each entry. Summary:

| ID | Defect | Status |
| --- | --- | --- |
| D1 | Typed Agora `ProposalCreated` events not decoded (150 on 0xcdf2…, 526 on 0x6e17…); Optimism history truncated | open, fix in S3 |
| D2 | Stored contract tallies wrong for struct-layout governors (1,002/1,002 on 0x6f3e…, 80/80 on 0x2bbe…) | open, fix in S3 |
| D3 | Election governors excluded wholesale | open, by design change (Q4) |
| D4 | 0xcfe4…aa0: log sums exceed contract tallies by about 0.6–1.5% | open, needs source |
| D5 | Rule changes over time not modelled; reads at `latest` | open, S7 |
| D6 | Voter counts include zero-weight votes | measured in S0/S1 |
| D7 | Frame covers the Governor family only | open, recall audit (S2) |
| D8 | `resolve.py` accepts weak evidence (1.4) | open, S5 |
| D9 | v1 `median_votes_per_proposal` counts vote **events** (incl. zero weight and repeats) and includes proposals with no votes; validate counts distinct voters. The two are not comparable. | documented; v2 metrics use nonzero distinct voters |
| D10 | v1 reports mixed populations: 88 vs 89, and "50 excluded by median" (C1) | corrected here |
| D11 | Group span measured on created timestamps of decoded proposals only; truncated when decoding fails (Optimism) | open, S3 |

### 1.4 Audit of `resolve.py` (M6)

What it does:
1. Takes the first 40 voters with nonzero weight.
2. Ranks contracts by how many of those voters appear in `DelegateVotesChanged` topics.
3. For each of the top 3 candidates, checks up to 8 votes (taken from the first 24 in log order) by calling `getPriorVotes` or `getPastVotes`.
4. Accepts the first candidate where every checked vote matches.

Weaknesses:
- **The "8/8" rule is not enforced.** Acceptance is `matched == checked > 0`, so 1/1 would pass. All 9 recorded resolutions happen to be 8/8, but the code permits less.
- **The snapshot rule is chosen per vote.** Four candidate snapshots are tried for each vote independently, so different votes can match under different rules.
- **The sample is not diverse.** The first 24 votes in log order can come from one proposal or a few voters.
- **No uniqueness test.** Remaining candidates are not checked once one passes. Two contracts with mirrored checkpoints (a wrapper and its underlying, or a fork) cannot be told apart.
- **Only one event type is seen.** Sources that do not emit `DelegateVotesChanged` (escrow, many staking wrappers, Aragon snapshot tokens) can never be found.
- **It only ran on governors that passed the v1 filters** (11 of 101), so it inherited their selection.

v2 use: the inference is kept as **supporting** evidence only. A voting-power source becomes `identified` only with an independent primary item:
- a governor getter;
- a verified source that references it;
- or the organisation's own documentation.

The weight check is strengthened: one fixed snapshot rule, a stratified sample across proposals and voters, all candidates tested, and uniqueness required.

---

## 2. Assessment of the proposed changes (as agreed)

| # | Proposal | Position |
| --- | --- | --- |
| 1 | Five-layer architecture | Agreed, plus layer 0 (immutable raw scan). |
| 2 | No exclusion from the base by voters, proposals, age or pass rate | Agreed. |
| 3 | Thresholds only with mathematical justification | Agreed. v2.1 sets **no** minimum-size thresholds for descriptive analysis (M2). Multilevel models are a later option, with no claim of bias removal (M3). |
| 4 | No "test" label from low participation | Agreed. Contracts are classified by authority evidence (5.D). |
| 5 | Same token ≠ same DAO | Agreed. Different token ≠ different DAO either. Links are typed and graded (M4). |
| 6 | Separate organisation, governance token, voting-power source, authority | Agreed. |
| 7 | Status for all 884 contracts | Agreed. Statuses are assigned by rules. Manual review is limited to defined queues, and every decision is an evidence record. |
| 8 | Three chains | Agreed. |
| 9 | Outcome fit is insufficient for counterfactuals | Agreed. H2 needs V4 (7.1). |
| 10 | Single-voter DAOs | Agreed (M1). Exercised concentration describes who decided. Eligible concentration describes how power was distributed. Neither is a corrected version of the other. Turnout and sole-voter shares are reported with both. |
| 11 | Estimand weighting | Decided: equally weighted DAO-level results are primary, proposal-level results secondary, value-weighted deferred (Q2). |

---

## 3. Population, frame and boundaries

### 3.1 Target population

Organisations whose decisions are taken by on-chain, weight-based voting (fungible token, NFT, stake or escrow) on Ethereum, Arbitrum One or OP Mainnet. The result must be binding: it executes, or authorises execution, through the mechanism under study (5.D). Off-chain voting with multisig execution is outside the population. The publication states this.

Mechanism families:
- **Discrete proposal-based:** Compound/OZ/Agora/Nouns governors, Aragon Voting and TokenVoting, Aave Governance.
- **Elections:** a separate stratum (Q4).
- **Continuous approval voting** (Maker/Sky Chief): a separate family with its own estimands (Q1).

### 3.2 Accessible frame (current)

| Family | Status |
| --- | --- |
| Compound Alpha | supported |
| Compound Bravo and forks | supported (struct-layout tallies) |
| OpenZeppelin Governor (incl. fractional, params) | supported |
| Agora (Optimism) | scanned; typed variants not decoded (D1) |
| Nouns-style | supported |
| OZ elections (n-winners, threshold) | scanned; mechanism not modelled (D3) |
| Aragon Voting, Aragon OSx TokenVoting | **in scope (Q1)**, not yet scanned |
| Aave Governance v2 / v3 | **in scope (Q1)**, not yet scanned |
| Maker/Sky Chief | separate family, not yet scanned |

### 3.3 Known limits

The frame consists of contracts emitting the signatures we scan. It is not a census of on-chain governance. Custom governors with renamed events, and storage-proof voting such as Snapshot X, are classified only after the recall audit.

### 3.4 Preliminary architecture recall audit (M10, before any expansion)

1. **Reference list.** Compile organisations with on-chain governance on the three chains from public, free sources: governance aggregators' DAO lists, protocol documentation, and the top protocols of a public TVL ranking. Record each source and access date.
2. **Expected contract.** For each organisation, record the voting contract and executor named by public sources, or `unknown`.
3. **Classification.** Each organisation is either:
   - (a) in the frame;
   - (b) in scope but on a not-yet-scanned architecture (Aragon, Aave);
   - (c) another architecture, recorded by name;
   - (d) off-chain or out of scope.

   Recall = (a) / (a + b + c), reported overall and by architecture.
4. **Labelling unknown events.** Topic0 profiles of the 88 contracts with votes but no recognised `ProposalCreated` are labelled against public event-signature databases.
5. **Decision.** The scan is expanded only for architectures whose expected share justifies a decoder plus verification ladder. That decision is recorded before any expansion.

Steps 1–3 use public web pages, not chain data. Step 4 uses raw pages already on disk plus a signature lookup.

### 3.5 Fixed time boundaries (Q8)

- **Cutoff:** `2026-11-01T00:00:00Z`.
- **Per-chain cutoff block:** the last block with timestamp < cutoff, stored once per chain.
- **Observation end block:** the frozen `scan_height` per chain, and the same for every supplement.
- **Inclusion:** a proposal is in the base if its creation block ≤ the cutoff block. Votes are included up to the observation end. Proposals still open at the observation end get the status `open_at_observation_end`.
- **Contract state:** read at fixed blocks, using the historical timepoints the mechanism itself uses (snapshot, quorum timepoint, rule epoch).
  - Current state is never substituted for unavailable historical state.
  - If a historical read is not available from a free endpoint, the value is recorded as `unavailable_historical` and the dependent verification level is not reached.

---

## 4. Data architecture

### 4.0 Layer 0: raw scan (immutable)

HyperSync pages and manifests (frozen height, half-open ranges, SHA-256 per file). Never edited. Supplements are added as new folders. The v1 state of all layers is frozen in S0 (`results/baseline_v1/manifest_files.csv`, `data/baselines/v1/`).

### 4.1 Layer 1: `governor_registry` (one row per contract)

Implemented in S1 (`results/registry/governor_registry.csv`). Columns fall into three groups.

**Registry fields:**

| Field | Values in S1 |
| --- | --- |
| `chain`, `address` | key |
| `identification_status` | Section 6.1 |
| `mechanism_family`, `mechanism_class`, `mechanism_evidence` | from events, or from v1 getter reads (marked as such) |
| `vp_source`, `vp_source_status` | `candidate_getter`, `candidate_inferred`, `unresolved`, `not_attempted`. Never `verified` in S1. |
| `vp_source_kind`, `governance_asset` | `not_checked` |
| `executor`, `executor_status`, `authority_status` | `not_checked` |
| `source_verified`, `rule_epochs` | `not_checked`, `not_built` |
| `dao_id` | empty until S6 |

**`v2_*` columns, recomputed from layer 0 with the current decoder:**
- event profile by event name, and `ProposalCreated` variant counts;
- created (all time / before cutoff), unparsed created, executed and canceled in window;
- vote events, zero-weight votes, malformed vote layouts, repeated (voter, proposal) pairs, votes on unregistered proposal ids;
- distinct voters, median nonzero voters per proposal, sole-voter proposals.

**`v1_*` columns, copied from the v1 outputs:** frame counts, family and counting mode read in v1, token and how it was obtained, group id, the stage where v1 stopped and the exact reason, and validation results.

### 4.2 Layer 2: `dao_registry` and `dao_links`

`dao_registry`, one row per organisation, with a permanent `dao_id` (Q6). It holds chains, contracts and their roles, mechanisms, voting-power sources and governance assets per period, executors, authority status, identification confidence, public name (only with confirmed identification, Q10) and evidence ids.

`dao_links`, one row per link between two subjects (contract, executor, voting-power source, organisation). Fields:
- `link_type`;
- `valid_from_block`, `valid_to_block`;
- `evidence_ids`;
- `confidence`: `primary`, `supporting` or `weak`;
- `direction`;
- `note`.

Membership is a researcher-reviewed conclusion drawn from these links (5.E), never an automatic closure over them.

### 4.3 Layer 3: proposals, votes, power

| Table | Content |
| --- | --- |
| `proposals` | chain, contract, proposal id, variant, module, type, creation block and timestamp, voting window, state at the fixed read block, status, contract tallies from the governor's verified reading method (D2), quorum and its timepoint, rule epoch id |
| `votes` | one row per vote event, never collapsed: chain, contract, proposal id, voter, support or option, weight, params, block, tx, log index, event type; candidate for elections |
| `delegation_events` | delegation and delegated-power events as emitted (e.g. `DelegateChanged`, `DelegateVotesChanged`), stored separately (Q7) |
| `eligible_voting_power` | (chain, vp_source, account, timepoint, power, reconstruction_method, verification_status). Timepoints are the snapshots the mechanism uses. Methods by kind of source in 6.5. |
| `executor_events` | role, ownership, admin and asset events naming an executor, with block |

### 4.4 Layer 4: verification

Per proposal, per contract, per rule epoch, and per (vp_source, timepoint) for eligible power: the level reached and the reasons for any failure. Manual decisions are versioned evidence records in `config/evidence/`: subject, claim, source URL or tx hash, access date, reviewer pseudonym.

### 4.5 Layer 5: analytic samples

Defined in code, with the reason for every condition. Building a sample never changes layers 0–4.

---

## 5. Identification algorithm

Steps run over every registry contract. Steps marked [network] are not executed before approval of the relevant stage.

**A. Mechanism.** Family and class from the event profile. Getter reads (`COUNTING_MODE()` etc.) are recorded with their read block. Classes: `proposal_binary`, `proposal_with_modules`, `election`, `continuous_approval`, `unknown`. Contracts with votes but no recognised `ProposalCreated` become `mechanism_unrecognized` and enter the labelling queue (3.4.4).

**B. Voting-power source (M6).**
- **Primary evidence** (any one): the governor's getter (`token()`, `comp()`, …); verified source code naming it; the organisation's documentation.
- **Supporting evidence:** delegation-event coverage among voters, and weight reconciliation under one fixed snapshot rule over a stratified sample, with every candidate tested and uniqueness required.
- `identified` requires a primary item and no contradicting evidence. Supporting evidence alone gives `candidate_inferred`.
- **Kind:** `erc20_votes`, `erc721_votes`, `staking_wrapper`, `escrow`, `snapshot_token` (Aragon MiniMe), `aave_power`, `aggregator`, `unknown`. Determined from interfaces, verified source and the reconstruction method that reconciles (6.5). [network]

**C. Governance asset.** For wrappers and escrows, the underlying asset, from the wrapper's getters or verified source. [network]

**D. Executor and authority (M5).** [network]
1. **Executor per period:** timelock or executor getters, plus executor-change events (`TimelockChange`, Compound `NewAdmin` / `NewPendingAdmin`, OZ `RoleGranted` / `RoleRevoked` on proposer and executor roles), each with a block.
2. **Authority** = the executor held a privilege, at that time, over contracts or assets **and** the governance mechanism could cause the executor to use it. Evidence types:
   - **E1 executed through the mechanism:** a `ProposalExecuted` of this contract matched to the executor's execution events in the same transaction, with calls to external contracts. A call alone proves the path, not a material privilege.
   - **E2 privilege held at time t:** ownership, admin or role events naming the executor, with no later revocation before t.
   - **E3 custody at time t:** assets held by the executor, computed from transfer logs.
3. **Status per period:**

   | Status | Condition |
   | --- | --- |
   | `binding_verified` | E2 or E3, **plus** evidence that the mechanism controlled the executor in that period (proposer/executor role, admin, or E1) |
   | `path_only` | E1 without E2/E3 |
   | `custody_unlinked` | E2/E3 without a demonstrated path from the mechanism |
   | `no_authority_evidence` | none of the above |

   A call to an external contract, or a holding, is never enough alone.

**E. Organisation links (M4).** Each candidate link is stored in `dao_links` with type, validity period, evidence and confidence.

| Link type | Default confidence | Note |
| --- | --- | --- |
| Organisation's own documentation or repository names the contract or executor | primary | dated by access |
| Authority hand-over executed through governance (old mechanism grants the new one control of the same executor) | primary | specific tx |
| Shared executor in overlapping or adjacent periods | supporting | an executor can serve several organisations, e.g. a shared multisig |
| Asset transfer between executors | supporting | can be a grant or a payment |
| Same voting-power source | weak | |
| Same deployer | weak | |
| Transitive chains of links | not evidence by themselves | each hop is evaluated separately |

Membership rule:
- A contract is assigned to an organisation when there is at least one primary link, or at least two independent supporting links with no contradicting evidence, and the assignment is recorded as an evidence record.
- Contracts linked only by weak links keep their own `dao_id`.
- Conflicts go to the manual queue.

**F. Naming (Q10).** A name is published only with confirmed identification (`primary` evidence). Otherwise the organisation is shown by its address.

**G. Status assignment** (6.1).

**H. Manual queues** (deterministic membership): unresolved voting-power source with authority evidence; conflicting links; `mechanism_unrecognized` with votes; naming. Queue sizes are reported.

---

## 6. Classification, measures and samples

### 6.1 Registry statuses (S1 values)

| `identification_status` | Meaning |
| --- | --- |
| `mechanism_unrecognized` | votes in frame but no recognised `ProposalCreated` at any time |
| `no_proposals_before_cutoff` | supported events, but no proposal created before cutoff |
| `decoding_incomplete` | some `ProposalCreated` or vote events cannot be decoded (e.g. D1) |
| `pending_vp_source` | proposals present, voting-power source unresolved or never attempted |
| `pending_identification` | voting-power source candidate known; executor, authority and organisation not yet checked |

Later statuses: `identified`, `identified_unnamed`, `vp_source_unresolved`, `out_of_frame_mechanism`. No status removes a contract from the registry.

### 6.2 Measures

**Exercised concentration (v1 E1):** N_eff, top-k shares, minimum-majority coalition (MMC), Gini, Hill numbers over cast weights of a proposal. Zero-weight votes are excluded from n and from the metrics but stored. For each proposal, report turnout, n nonzero voters and a sole-voter flag. For modules and elections, see 6.5.

**Eligible concentration (Q7):** the same metrics over eligible voting power at the proposal's snapshot (`eligible_voting_power`). **Turnout** = cast weight / total eligible power at the snapshot, where that total is defined by the mechanism.

**Quorum and coalition measures (M9).** Defined for proposals whose quorum value and counting basis are verified (V3 for the epoch). Otherwise they are marked `quorum_unverified`. Let `B` be the votes counted toward quorum under the rule (e.g. for + abstain) and `Q` the quorum.

| Measure | Definition |
| --- | --- |
| **Quorum coverage** | `Σ_{v∈B} w_v / Q`. Reported as a ratio; ≥1 means quorum met. |
| **Minimum quorum coalition (MQC)** | smallest number of voters whose quorum-counted weight reaches `Q` (greedy by weight, which is exact for a sum threshold). Undefined if quorum was not met. |
| **Solo quorum rate** | share of decided proposals with MQC = 1, i.e. one voter alone reached quorum. Reported per DAO-year. |
| **Quorum dependency (top-k)** | among proposals that met quorum, the share that would fail quorum if the k largest quorum-counted voters were removed (k = 1 primary, 2–3 secondary). Equivalently the share with MQC ≤ k when the remaining weight is below `Q`. Reported with the distribution of MQC. |
| **Minimum winning coalition (MWC)** | for passed proposals, the smallest set of actual voters whose votes alone, under the verified rule of the epoch, reproduce passage (quorum and majority or approval threshold). Computed exactly by search over voters sorted by weight within each side, since the rules are monotone in for-weight. For defeated proposals, the analogous minimum blocking coalition is reported. Requires V4. |

### 6.3 Analytic samples (M2, Q2, Q3)

| Sample | Condition | Reason |
| --- | --- | --- |
| Primary population | organisations whose contracts have `authority_status = binding_verified` in the period (Q3) | Q3 |
| Secondary population | all other registry organisations, analysed separately and never pooled into the headline | Q3 |
| H1 exercised, proposal level | decided proposal, votes verified (V2), ≥1 nonzero voter | metric undefined otherwise |
| H1 eligible | eligible power reconstructed and reconciled (7.4) for the snapshot | quantity must exist |
| DAO-level results (primary estimand, Q2) | every organisation with ≥1 qualifying proposal in the period | equal weight per organisation. No minimum count (M2). The number of proposals is reported with each value. |
| Proposal-level results (secondary estimand) | all qualifying proposals, equal weight per proposal | Q2 |
| H2 | V4 for the proposal's rule epoch, standard (non-module) proposals; module proposals only after their rules reach V3/V4 (Q5) | Q5, M3 |
| H3 | calendar years (Q11); rolling windows as a supplement | Q11 |
| H4 | ≥2 calendar years with ≥1 qualifying proposal each | defined only across periods |
| Strata | mechanism (binary, modules, elections, continuous), chain, authority status | Q3, Q4 |

**Uncertainty.** Proposals of one DAO are not independent: the same delegates and a shared agenda. Any interval estimate must use a method that respects within-DAO dependence, such as a block bootstrap over proposals in time order, or report descriptive dispersion (IQR) without a probability statement. No distribution-free median interval assuming independence is used.

### 6.4 Model-based analysis (M3)

Multilevel models are considered only after the descriptive results. If used, they are presented as models with stated assumptions, with no claim of unbiasedness or bias removal.

### 6.5 Mechanism-specific reconstruction

**Eligible power, by kind of source:**

| Kind | Reconstruction | Reconciliation target |
| --- | --- | --- |
| ERC20Votes / Comp-style / ERC721Votes | replay of `DelegateVotesChanged` (or the delegate and transfer history) to the snapshot | `getPastVotes` / `getPriorVotes` at the snapshot |
| Staking wrapper with checkpoints | wrapper's own checkpoint events | wrapper's past-votes getter |
| Escrow (time-decaying) | lock events plus the decay function from verified source | escrow's balance-at getter |
| Aragon MiniMe snapshot token | transfer replay to the snapshot block | `balanceOfAt(account, snapshot)` |
| Aave power | delegation and balance events per the version's power function | `getPowerAtBlock` or the v3 equivalent |

**Exercised weight for non-binary votes (Q5):**
- **Module proposals (approval, optimistic):** one weight per voter per proposal. Options are recorded separately, and the weight is never counted once per option. The module's tally is reconciled against the per-option sums.
- **Elections:** a voter may split weight across candidates in one or several events. Per-voter weight is the sum across candidates. The per-candidate tally is reconciled with the contract.
- **Fractional voting:** several partial votes per voter are summed per voter. The split across for, against and abstain is kept.

Repeated (voter, proposal) events outside these mechanisms are a verification failure.

---

## 7. Verification

### 7.1 Ladder

| Level | Requirement |
| --- | --- |
| V0 decoded | every log decodes. Layouts, including `indexed` flags, come from the verified ABI where it exists. |
| V1 complete | main scan and every supplement cover `[0, observation end]` without gaps |
| V2 votes verified (M8) | (a) event identifiers (tx hash, log index) unique, with no duplicate across pages or supplements; (b) voter attribution correct for the layout (indexed topic or data word, per family); (c) per proposal, sums **per option** equal the contract's per-option tallies, read by the governor's fixed method; (d) the aggregation mechanism (6.5) applied and repeated votes explained by it; (e) stored tallies come from that method (D2) |
| V3 mechanism source-verified | counting, quorum, state and threshold code of the implementation in force in the epoch is verified source, and the rule and quorum getter extracted from it are recorded |
| V4 outcome-verified | the V3 rule reproduces every decided outcome in the epoch |
| P1 eligible power complete | every event of the source's reconstruction method is covered over `[0, snapshot]` |
| P2 eligible power reconciled (M7) | reconstructed values equal contract state at the snapshot for (i) every voter of the proposal and (ii) a random sample of non-voting accounts, plus the total where the contract exposes it. Any mismatch fails P2 for that (source, snapshot). |

H1 exercised needs V2. H1 eligible needs P2. H2 needs V4.

### 7.2 Points of the audit request

1. **Prefilters:** removed from the base (1.1, 6.3).
2. **Token and voting-power source:** primary and supporting evidence, M6 (5.B).
3. **ABI and source:** from Sourcify (free, no account), or a block-explorer API with a free account key, no payment. Unverified contracts cannot reach V3.
4. **Stored tallies after struct layout:** D2, fixed in S3, with a test that stored tallies equal log sums per option.
5. **Historical rule changes:** rule epochs from `Upgraded`, `QuorumNumeratorUpdated`, `VotingPeriodSet`, `VotingDelaySet`, `ProposalThresholdSet`, `TimelockChange`, Agora proposal-type changes and Compound-timelock admin and delay changes. V3 and V4 are evaluated per epoch.
6. **Quorum ambiguity:** the getter is taken from the verified source of the epoch. Outcome fitting is only a consistency check.
7. **Votes vs mechanism:** separate levels.
8. **Zero weights, repeated votes, nonstandard counting:** measured in S0/S1 (D6), with aggregation rules per mechanism (6.5).

### 7.3 Decoder changes

A new layout is added only with the verified ABI or a hand-checked real log, a unit test built from that log, and `unparsed = 0` afterwards.

### 7.4 Eligible power verification

See P1 and P2. Reconciliation reads at historical timepoints need historical state. Where a free endpoint cannot serve it, P2 is recorded as not reached, never approximated with current state (Q8).

---

## 8. Completion criteria per stage

| Stage | Done when |
| --- | --- |
| **S0** Baseline freeze | Every file under `data/`, `config/`, `results/collection/`, `config.yaml`, `research_design.md` and `src/` is hashed (`results/baseline_v1/manifest_files.csv`). Derived outputs are copied to `data/baselines/v1/`. `hn baseline --verify` reports 0 changed. Zero-weight and repeated votes are measured for the v1 vote table. D1–D11 are registered. |
| **S1** Registry | One row for every contract emitting a scanned event (≥ the 884 of the v1 frame). Every row has `identification_status`, mechanism fields with evidence type, the voting-power source status and the v1 stage and reason. `s1_checks.csv` passes (registry ⊇ v1 frame, no contract marked verified) or every failed check is explained in the S1 report. No filter applied. |
| S2 | Preliminary recall audit published (3.4). Decision on scan expansion recorded. |
| S3 | D1, D2, D11 fixed. Affected contracts re-derived from layer 0. V0 and V1 for every registry contract with a supported mechanism. |
| S4 | Source retrieval for registry contracts (free sources). `abi_unverified` flagged. |
| S5 | Voting-power sources (primary evidence) and executors per period. |
| S6 | Authority per period. `dao_links` and `dao_registry`. Manual queues processed. Origin documented as the worked example. |
| S7 | Rule epochs. V2 to V4 for all proposal-based contracts. |
| S8 | Eligible power (P1, P2) per source and snapshot. |
| S9 | Architecture extensions per the S2 decision (Aragon, Aave), each through S3–S8. |
| S10 | Analytic samples frozen and tagged, before any hypothesis metric is computed on them. |

Each stage ends with a git tag and a report.

---

## 9. Reuse of existing data and code

| Component | Decision |
| --- | --- |
| Raw HyperSync pages and supplements | reused unchanged (layer 0) |
| `rpc.py`, `hs.py` (scan, supplement, inspect) | reused |
| `decode.py` | reused, fixed in S3 (D1), ABI-driven |
| `select.py` | its per-contract summary logic is reused by `registry.py`; prefilters and token grouping retired |
| `resolve.py` | retained as a supporting-evidence generator after the M6 changes (S5) |
| `views.py`, `collect.py` | reused, with fixed read blocks and a scope of all registry contracts |
| `validate.py` | split into V2 reconciliation and V4 consistency; the satellite and set A/B logic is retired |
| `outcome.py` | reused under V3/V4 |
| `interim/*` | reused where read method and block remain valid; otherwise re-read in S7 |
| v1 outputs | frozen in S0 and kept as the "v1 sample" for sensitivity comparisons |
| New: `baseline.py` (S0), `registry.py` (S1) | added in 2.1 |

---

## 10. Plan

| Stage | Content | Network |
| --- | --- | --- |
| S0, S1 | authorised; offline | none |
| S2 | recall audit (public web pages, signature lookup) | web pages only |
| S3 | decoder fixes, re-derivation from layer 0 | none |
| S4–S8 | source, voting-power, executor, authority, epochs, eligible power | free HyperSync and public RPC, after approval of each stage |
| S9 | architecture extensions | free HyperSync, after S2 decision |
| S10 | sample freeze; metrics module | none |

Costs: every step uses free services only. Any step needing an account key or historical state from a free endpoint is announced before it runs.

---

## 11. New open questions

1. **N1.** Membership rule in 5.E: one primary link, or two independent supporting links. Accept this threshold?
2. **N2.** Primary population (Q3) is defined per period. Should an organisation count in the primary population only for the years in which authority is `binding_verified`?
3. **N3.** Eligible power for Aave v3 cross-chain voting (voting machines on other chains) may need chains outside the three. Treat voting power measured on Ethereum only, or extend to those voting chains for Aave alone?
4. **N4.** Maker/Sky continuous voting: which estimand? For example, concentration of approval weight on the hat over time.

## 12. Researcher decisions on Q1–Q11 (2026-12-05)

| Q | Decision |
| --- | --- |
| Q1 | Extend to Aragon and Aave Governance. Other architectures are classified after the recall audit. Maker/Sky continuous voting is treated separately from discrete proposal-based mechanisms. |
| Q2 | Primary estimand: equally weighted DAO-level results. Also equally weighted proposal-level results. Value-weighted deferred. |
| Q3 | Primary analytic sample: governance with confirmed authority. Unconfirmed-authority contracts are kept and analysed separately. |
| Q4 | Elections kept, analysed as a separate mechanism stratum. |
| Q5 | Module proposals in H1/H3 if each participant's weight is reconstructed without double counting. H2 only after their rules are confirmed. |
| Q6 | One permanent `dao_id` per organisation, with separate chains, contracts, mechanisms and historical periods. |
| Q7 | Eligible voting power studied, not limited to delegation events. An `eligible_voting_power` table with a reconstruction method per governance type. Delegation events stored separately. |
| Q8 | Fixed blocks and historical timepoints as the mechanism defines them. Unavailable historical state is never replaced by current state. |
| Q9 | The researcher's professional participation in governance will be disclosed. Wording agreed before publication. Project stays pseudonymous. Public data only. The researcher has stated that the study does not concern the organisation the researcher works with, and that no conflict of interest exists. |
| Q10 | Names published with confirmed identification. Other organisations are shown by address. |
| Q11 | Calendar years primary. Rolling windows supplementary. |
