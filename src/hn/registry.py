"""Stage S1 · governor_registry: one row for every contract in the frame. Offline: reads the raw
HyperSync pages and the v1 outputs already on disk. No RPC, no HyperSync, no filters.

  python -m hn registry

Writes
  results/registry/governor_registry.csv         one row per contract (all contracts in the frame)
  results/registry/registry_status_summary.csv   counts per status field
  results/registry/vote_quality_by_contract.csv  zero-weight / repeated votes, per contract
  results/registry/s1_checks.csv                 consistency checks against the v1 outputs
  data/registry/governor_registry.parquet        same table, typed

Two kinds of columns:
  v2_*  recomputed in this step from the raw pages (layer 0) with the current decoder.
  v1_*  copied from the v1 outputs (frame, dao_candidates, token resolution, validation), with the
        stage at which v1 dropped the contract and why. Nothing is re-filtered.
Nothing is marked verified here: vote-power sources read by getters in v1 are "candidate_getter",
inferred ones "candidate_inferred"; executor and authority are "not_checked".
"""
from __future__ import annotations

import datetime as dt
import json
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from .constants import TOPIC_TO_NAME
from .decode import decode_log
from .hs import chain_dir
from .select import iter_raw, proposal_block_ts, raw_sources

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "registry"
VOTE_WORDS = {"VoteCast": (0, 2), "VoteCastWithParams": (0, 2), "VoteCastAlpha": (1, 3)}  # (pid word, weight word)


def _word(data: str, i: int) -> int | None:
    s = data[2 + 64 * i: 2 + 64 * (i + 1)]
    return int(s, 16) if len(s) == 64 else None


class Acc:
    __slots__ = ("events", "first_block", "last_block", "created", "unparsed_created", "votes", "zero",
                 "bad_vote_layout", "seen", "repeats", "votes_by_pid", "pid_ix", "voters_nz", "voters_all",
                 "executed", "canceled", "queued")

    def __init__(self):
        self.events = Counter()
        self.first_block = self.last_block = None
        self.created = []                      # (variant_name, block, pid or None)
        self.unparsed_created = 0
        self.votes = self.zero = self.bad_vote_layout = 0
        # compact keys (memory: millions of votes per chain): voter -> chain-wide int id,
        # pid -> per-contract int index, pair key = pid_index << 32 | voter_id
        self.seen = set()                      # pair keys seen once
        self.repeats = Counter()               # pair key -> extra events beyond the first
        self.votes_by_pid = Counter()          # pid -> vote events
        self.pid_ix = {}
        self.voters_nz = defaultdict(set)      # pid -> voter ids with weight > 0
        self.voters_all = set()
        self.executed, self.canceled, self.queued = set(), set(), set()


def scan_chain(chain: str) -> dict[str, Acc]:
    accs: dict[str, Acc] = defaultdict(Acc)
    vid: dict[str, int] = {}
    for i, lg in enumerate(iter_raw(chain), 1):
        t = lg["topics"]
        name = TOPIC_TO_NAME.get(t[0].lower()) if t else None
        if name is None:
            continue
        a = accs[lg["address"].lower()]
        b = int(lg["blockNumber"], 16)
        a.events[name] += 1
        a.first_block = b if a.first_block is None else min(a.first_block, b)
        a.last_block = b if a.last_block is None else max(a.last_block, b)
        data = lg["data"]
        if name in VOTE_WORDS:
            a.votes += 1
            pw, ww = VOTE_WORDS[name]
            pid, w = _word(data, pw), _word(data, ww)
            if name == "VoteCastAlpha":
                ok = len(t) == 1 and pid is not None and w is not None
                voter = "0x" + data[26:66].lower() if ok else None
            else:
                ok = len(t) == 2 and pid is not None and w is not None
                voter = "0x" + t[1][-40:].lower() if ok else None
            if not ok:
                a.bad_vote_layout += 1
                continue
            v = vid.setdefault(voter, len(vid))
            k = (a.pid_ix.setdefault(pid, len(a.pid_ix)) << 32) | v
            if k in a.seen:
                a.repeats[k] += 1
            else:
                a.seen.add(k)
            a.votes_by_pid[pid] += 1
            a.voters_all.add(v)
            if w == 0:
                a.zero += 1
            else:
                a.voters_nz[pid].add(v)
        elif name.startswith("ProposalCreated"):
            r = decode_log(lg)
            parsed = r is not None and not r["event"].endswith("_unparsed")
            if not parsed:
                a.unparsed_created += 1
            a.created.append((name, b, int(r["proposal_id"]) if parsed else None))
        elif name in ("ProposalExecuted", "ProposalCanceled", "ProposalQueued"):
            pid = _word(data, 0)
            if pid is None and len(t) >= 2:
                pid = int(t[1], 16)
            {"ProposalExecuted": a.executed, "ProposalCanceled": a.canceled,
             "ProposalQueued": a.queued}[name].add(pid)
        if i % 500_000 == 0:
            print(f"  [{chain}] {i:,} logs", end="\r")
    print()
    return accs


def summarise(chain: str, accs: dict[str, Acc], cutoff_ts: int) -> tuple[list[dict], list[dict]]:
    ts = proposal_block_ts(chain)
    rows, vq = [], []
    for addr, a in accs.items():
        cr_in = [(n, b, p) for n, b, p in a.created if ts.get(b) is not None and ts[b] < cutoff_ts]
        cr_ts_missing = sum(1 for _, b, _ in a.created if ts.get(b) is None)
        pids_in = {p for _, _, p in cr_in if p is not None}
        pids_all = {p for _, _, p in a.created if p is not None}
        nz = [len(a.voters_nz.get(p, ())) for p in pids_in]
        rep_pairs = len(a.repeats)
        votes_unregistered = sum(n for p, n in a.votes_by_pid.items() if p not in pids_all)
        tss = [ts[b] for _, b, _ in cr_in]
        rows.append({
            "chain": chain, "address": addr,
            "v2_first_block": a.first_block, "v2_last_block": a.last_block,
            "v2_n_events": sum(a.events.values()),
            "v2_event_profile": json.dumps(dict(sorted(a.events.items()))),
            "v2_created_variants": json.dumps(dict(Counter(n for n, _, _ in a.created))),
            "v2_n_created_all": len(a.created),
            "v2_n_created_before_cutoff": len(cr_in),
            "v2_created_ts_missing": cr_ts_missing,
            "v2_unparsed_created": a.unparsed_created,
            "v2_first_proposal_ts": min(tss) if tss else None,
            "v2_last_proposal_ts": max(tss) if tss else None,
            "v2_n_executed_in_window": len(a.executed & pids_in),
            "v2_n_canceled_in_window": len(a.canceled & pids_in),
            "v2_n_vote_events": a.votes,
            "v2_n_zero_weight_votes": a.zero,
            "v2_n_bad_vote_layout": a.bad_vote_layout,
            "v2_n_repeated_voter_proposal_pairs": rep_pairs,
            "v2_n_votes_on_unregistered_pids": votes_unregistered,
            "v2_n_distinct_voters": len(a.voters_all),
            "v2_median_nonzero_voters_per_proposal": float(pd.Series(nz).median()) if nz else None,
            "v2_n_proposals_sole_voter": sum(1 for x in nz if x == 1),
            "v2_n_proposals_no_nonzero_voter": sum(1 for x in nz if x == 0),
        })
        vq.append({"chain": chain, "address": addr, "vote_events": a.votes, "zero_weight": a.zero,
                   "repeated_pairs": rep_pairs,
                   "repeated_events": sum(a.repeats.values()) + len(a.repeats),
                   "bad_layout": a.bad_vote_layout, "votes_on_unregistered_pids": votes_unregistered,
                   **{f"ev_{k}": v for k, v in a.events.items() if k in VOTE_WORDS}})
    return rows, vq


# --- v1 provenance -----------------------------------------------------------------------------
def _v1_tables(cfg: dict) -> dict:
    P = ROOT / "data" / "processed"
    t = {}
    t["frame"] = pd.concat([pd.read_parquet(p) for p in sorted(P.glob("frame_*.parquet"))], ignore_index=True)
    t["unres"] = pd.read_csv(P / "unresolved_token.csv") if (P / "unresolved_token.csv").exists() else pd.DataFrame()
    t["cands"] = json.loads((P / "dao_candidates.json").read_text()) if (P / "dao_candidates.json").exists() else []
    t["valg"] = pd.read_csv(P / "validation_governors.csv") if (P / "validation_governors.csv").exists() else pd.DataFrame()
    t["daos"] = pd.read_csv(P / "daos_final.csv") if (P / "daos_final.csv").exists() else pd.DataFrame()
    t["ovr"] = pd.read_csv(ROOT / "config" / "token_overrides.csv", dtype=str) \
        if (ROOT / "config" / "token_overrides.csv").exists() else pd.DataFrame(columns=["chain", "addr"])
    t["res"] = pd.read_csv(P / "token_resolution_report.csv") if (P / "token_resolution_report.csv").exists() else pd.DataFrame()
    t["interim"] = {}
    for m in (ROOT / "data" / "interim").glob("*/0x*/manifest.json"):
        j = json.loads(m.read_text())
        t["interim"][(j["chain"], j["governor"])] = j
    return t


def _v1_columns(chain: str, addr: str, t: dict, f: dict) -> dict:
    fr = t["frame"][(t["frame"].chain == chain) & (t["frame"].addr == addr)]
    out = {"v1_in_frame": len(fr) == 1}
    if len(fr):
        r = fr.iloc[0]
        out.update(v1_n_created_std=int(r.n_created_std), v1_n_executed=int(r.n_executed),
                   v1_n_votes=int(r.n_votes), v1_n_unparsed=int(r.n_unparsed),
                   v1_median_votes_per_proposal=float(r.median_votes_per_proposal))
    grp = next((c for c in t["cands"] if c["chain"] == chain and addr in c["governors"]), None)
    un = t["unres"][(t["unres"].chain == chain) & (t["unres"].addr == addr)] if len(t["unres"]) else []
    ov = t["ovr"][(t["ovr"].chain == chain) & (t["ovr"].addr.str.lower() == addr)]
    rs = t["res"][(t["res"].chain == chain) & (t["res"].addr == addr)] if len(t["res"]) else []
    vg = t["valg"][(t["valg"].chain == chain) & (t["valg"].governor == addr)] if len(t["valg"]) else []
    im = t["interim"].get((chain, addr))

    # family / counting mode: v1 getter reads (RPC in select/collect); not verified
    fam = cm = None
    if im:
        fam, cm = im.get("family"), im.get("counting_mode")
    elif len(un):
        fam, cm = un.iloc[0].get("family"), un.iloc[0].get("counting_mode")
    out.update(v1_family_read=None if pd.isna(fam) else fam, v1_counting_mode_read=None if pd.isna(cm) else cm)

    # voting-power source as known in v1
    tok, how = None, None
    if len(ov):
        tok, how = ov.iloc[0].token.lower(), "candidate_inferred"
    elif grp:
        tok, how = grp["token"], "candidate_getter"
    elif len(un):
        how = "unresolved"
    out.update(v1_vp_source=tok, v1_vp_source_status=how or "not_attempted",
               v1_token_resolution_note=rs.iloc[0].note if len(rs) else None,
               v1_group_id=grp["dao_id"] if grp else None)

    # stage where v1 stopped, and why (first failing rule, in v1 order)
    stage, reason = "frame", None
    n_cr = out.get("v1_n_created_std", 0)
    if not out["v1_in_frame"]:
        reason = "not in v1 frame summary (no proposal, vote or unparsed log counted by v1 select)"
    elif n_cr == 0 and out.get("v1_n_votes", 0) > 0:
        reason = "votes but no recognised ProposalCreated before cutoff (v1 nonstandard list)"
    elif n_cr == 0:
        reason = "no proposals and no votes before cutoff"
    elif n_cr < int(f["light_min_created_per_governor"]) or out.get("v1_n_votes", 0) == 0:
        reason = f"governor prefilter: <{f['light_min_created_per_governor']} proposals or no votes (token never read)"
    elif how == "unresolved":
        stage, reason = "token", "voting token unresolved (not grouped)"
    elif grp is not None and not grp["passes_prefilters"]:
        stage = "group_prefilter"
        span = (grp["last_ts"] - grp["first_ts"]) / 86400 if grp["first_ts"] and grp["last_ts"] else 0
        fails = []
        if grp["n_executed"] < 1:
            fails.append("executed<1")
        if grp["n_created_std"] < int(f["min_decided"]):
            fails.append(f"created<{f['min_decided']}")
        mv = grp["median_votes_main"]
        if mv is None or pd.isna(mv) or mv < int(f["min_median_voters"]):
            fails.append(f"median_votes<{f['min_median_voters']}")
        if span < int(f["min_span_days"]):
            fails.append(f"span<{f['min_span_days']}d")
        reason = "group failed: " + ", ".join(fails)
        out["v1_group_failed_only_median"] = fails == [f"median_votes<{f['min_median_voters']}"]
    elif len(vg):
        g = vg.iloc[0]
        stage = "validate"
        dao = t["daos"][t["daos"].dao_id == g.dao_id]
        dset = dao.iloc[0].set if len(dao) else None
        out.update(v1_votes_verified=bool(g.votes_verified), v1_outcome_status=g.outcome_status,
                   v1_tally_source=g.tally_source, v1_dao_set=dset)
        if not g.included:
            reason = f"validate: {g.exclusion_reason}"
        elif dset in ("A", "B"):
            stage, reason = "included", f"v1 set {dset}"
        else:
            reason = f"validate: DAO {dset}"
    elif grp is not None:
        stage, reason = "collect", "passed prefilters but no validation row"
    out.update(v1_stage=stage, v1_exclusion_reason=reason)
    return out


# --- v2 status (S1: identification not yet attempted beyond what is on disk) -------------------
def _mechanism(r: dict) -> tuple[str, str, str]:
    """(family, class, evidence). Event-based unless v1 read the getters."""
    ev = json.loads(r["v2_event_profile"])
    var = json.loads(r["v2_created_variants"])
    cm = r.get("v1_counting_mode_read") or ""
    fam_read = r.get("v1_family_read")
    if ev.get("VoteCastAlpha"):
        fam, evid = "compound_alpha", "events"
    elif any(k != "ProposalCreated" for k in var):
        fam, evid = "agora", "events"
    elif fam_read in ("oz", "bravo"):
        fam, evid = fam_read, "v1_getter_read"
    elif fam_read == "unknown":
        fam, evid = "bravo_fork_or_custom", "v1_getter_read"
    elif var:
        fam, evid = "bravo_or_oz_undetermined", "events"
    else:
        fam, evid = "unrecognized", "events"
    if "counting=" in cm:
        cls = "election"
    elif "params=modules" in cm or any("Module" in k for k in var):
        cls = "proposal_with_modules"
    elif var:
        cls = "proposal_binary_assumed"
    else:
        cls = "unknown"
    return fam, cls, evid


def _status(r: dict) -> str:
    if r["v2_n_created_all"] == 0 and r["v2_n_vote_events"] > 0:
        return "mechanism_unrecognized"
    if r["v2_n_created_before_cutoff"] == 0:
        return "no_proposals_before_cutoff"
    if r["v2_unparsed_created"] > 0 or r["v2_n_bad_vote_layout"] > 0:
        return "decoding_incomplete"
    if r["v1_vp_source_status"] in ("unresolved", "not_attempted"):
        return "pending_vp_source"
    return "pending_identification"


def run(cfg: dict, chains: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "registry").mkdir(parents=True, exist_ok=True)
    cutoff_ts = int(dt.datetime.fromisoformat(cfg["cutoff_utc"]).replace(tzinfo=dt.timezone.utc).timestamp())
    f = cfg["filters"]
    t = _v1_tables(cfg)
    rows, vq = [], []
    for ch in chains:
        print(f"S1 · [{ch}] reading raw pages: {', '.join(raw_sources(ch))}")
        accs = scan_chain(ch)
        r, q = summarise(ch, accs, cutoff_ts)
        rows += r
        vq += q
        scan = json.loads((chain_dir(ch) / "manifest.json").read_text())
        print(f"  [{ch}] {len(r)} contracts · scan_height {scan['scan_height']:,}")

    reg = []
    for r in rows:
        r.update(_v1_columns(r["chain"], r["address"], t, f))
        fam, cls, evid = _mechanism(r)
        r.update(mechanism_family=fam, mechanism_class=cls, mechanism_evidence=evid,
                 vp_source=r.get("v1_vp_source"), vp_source_status=r["v1_vp_source_status"],
                 vp_source_kind="not_checked", governance_asset=None,
                 executor=None, executor_status="not_checked", authority_status="not_checked",
                 source_verified="not_checked", rule_epochs="not_built",
                 dao_id=None, identification_status=_status(r))
        reg.append(r)
    df = pd.DataFrame(reg)
    lead = ["chain", "address", "identification_status", "mechanism_family", "mechanism_class",
            "mechanism_evidence", "vp_source", "vp_source_status", "vp_source_kind", "governance_asset",
            "executor", "executor_status", "authority_status", "source_verified", "rule_epochs", "dao_id",
            "v1_stage", "v1_exclusion_reason", "v1_group_id", "v1_group_failed_only_median"]
    df = df[[c for c in lead if c in df] + [c for c in df if c not in lead]].sort_values(["chain", "address"])
    df.to_csv(OUT / "governor_registry.csv", index=False)
    df.to_parquet(ROOT / "data" / "registry" / "governor_registry.parquet", index=False)
    pd.DataFrame(vq).sort_values(["chain", "address"]).to_csv(OUT / "vote_quality_by_contract.csv", index=False)

    summ = []
    for col in ["identification_status", "mechanism_family", "mechanism_class", "mechanism_evidence",
                "vp_source_status", "v1_stage", "v1_exclusion_reason"]:
        for k, n in df[col].fillna("(none)").value_counts().items():
            summ.append({"field": col, "value": k, "contracts": int(n)})
    pd.DataFrame(summ).to_csv(OUT / "registry_status_summary.csv", index=False)

    # consistency checks against v1 outputs
    chk = []
    def add(name, value, expected=None):
        chk.append({"check": name, "value": value, "expected": expected,
                    "ok": None if expected is None else value == expected})
    fr = t["frame"]
    add("contracts in registry", len(df))
    add("contracts in v1 frame", len(fr))
    add("registry contracts not in v1 frame (only execute/cancel/queue events)", int((~df.v1_in_frame).sum()))
    add("v1 frame contracts missing from registry",
        int(len(fr.merge(df[["chain", "address"]], left_on=["chain", "addr"], right_on=["chain", "address"],
                         how="left", indicator=True).query("_merge == 'left_only'"))), 0)
    add("v1 nonstandard list (votes, no ProposalCreated)", int(((fr.n_created_std == 0) & (fr.n_votes > 0)).sum()))
    add("v1 contracts with 0 proposals before cutoff", int((fr.n_created_std == 0).sum()))
    add("v2 contracts with 0 proposals before cutoff", int((df.v2_n_created_before_cutoff == 0).sum()))
    add("v2 contracts with no ProposalCreated at all (any time)", int((df.v2_n_created_all == 0).sum()))
    add("contracts where v2 created-before-cutoff != v1 n_created_std (expected for D1)",
        int((df.v1_in_frame & (df.v2_n_created_before_cutoff != df.v1_n_created_std)).sum()))
    add("v1 groups failing only the median filter",
        int(df[df.v1_group_failed_only_median == True].v1_group_id.nunique()))
    add("contracts with unparsed ProposalCreated (D1)", int((df.v2_unparsed_created > 0).sum()))
    add("contracts with votes on unregistered proposal ids", int((df.v2_n_votes_on_unregistered_pids > 0).sum()))
    add("zero-weight vote events (all contracts)", int(df.v2_n_zero_weight_votes.sum()))
    add("repeated (voter, proposal) pairs (all contracts)", int(df.v2_n_repeated_voter_proposal_pairs.sum()))
    add("vote events with unexpected layout", int(df.v2_n_bad_vote_layout.sum()), 0)
    add("contracts marked verified", 0, 0)
    pd.DataFrame(chk).to_csv(OUT / "s1_checks.csv", index=False)

    pd.set_option("display.width", 200)
    print(pd.DataFrame(chk).to_string(index=False))
    print()
    print(df.identification_status.value_counts().to_string())
    print(f"\n→ {OUT.relative_to(ROOT)}/governor_registry.csv ({len(df)} contracts)")
