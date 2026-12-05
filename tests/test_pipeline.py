"""Offline tests: no network, no BigQuery. Run with `pytest -q`."""
import gzip
import json

import pytest
from eth_abi import encode

from hn import validate
from hn.constants import TOPIC
from hn.decode import decode_log
from hn.outcome import passes, quorum_basis, flip_mechanism
from hn.rpc import Rpc, RpcError

GOV = "0x" + "ab" * 20
VOTER = "0x" + "cd" * 20


def _log(topic0, data: bytes, topics_extra=(), block=100, idx=0, tx="0x01"):
    return {"address": GOV, "topics": [topic0, *topics_extra], "data": "0x" + data.hex(),
            "blockNumber": hex(block), "transactionHash": tx, "logIndex": hex(idx)}


def _voter_topic(addr):
    return "0x" + "00" * 12 + addr[2:]


def created(pid, start=10, end=20, desc="Test proposal"):
    data = encode(["uint256", "address", "address[]", "uint256[]", "string[]", "bytes[]",
                   "uint256", "uint256", "string"],
                  [pid, VOTER, [VOTER], [0], [""], [b""], start, end, desc])
    return _log(TOPIC["ProposalCreated"], data, idx=pid)


def vote(pid, support, weight, voter=VOTER, idx=0, tx="0x02"):
    data = encode(["uint256", "uint8", "uint256", "string"], [pid, support, weight, "why"])
    return _log(TOPIC["VoteCast"], data, [_voter_topic(voter)], idx=idx, tx=tx)


# --- decoding -------------------------------------------------------------------
def test_decode_created_and_vote():
    p = decode_log(created(7))
    assert p["event"] == "ProposalCreated" and p["proposal_id"] == "7" and p["end_block"] == 20
    v = decode_log(vote(7, 1, 10**24))
    assert v["voter"] == VOTER and v["support"] == 1 and int(v["weight"]) == 10**24


def test_decode_alpha_vote_and_params():
    data = encode(["address", "uint256", "bool", "uint256"], [VOTER, 3, False, 5])
    a = decode_log(_log(TOPIC["VoteCastAlpha"], data))
    assert a["voter"] == VOTER and a["support"] == 0 and a["proposal_id"] == "3"
    data = encode(["uint256", "uint8", "uint256", "string", "bytes"], [3, 255, 9, "", b"\x01"])
    w = decode_log(_log(TOPIC["VoteCastWithParams"], data, [_voter_topic(VOTER)]))
    assert w["has_params"] is True and w["support"] == 255


def test_decode_invalid_utf8_description():
    good = created(1, desc="x")
    raw = bytes.fromhex(good["data"][2:])
    bad = raw.replace(b"x", b"\xff", 1)  # last string payload byte
    good["data"] = "0x" + bad.hex()
    assert decode_log(good)["proposal_id"] == "1"


def test_select_pid_voter_offsets_match_abi_layout():
    """select._pid_and_voter slices raw hex without full ABI decoding."""
    from hn.select import _pid_and_voter
    data = "0x" + encode(["address", "uint256", "bool", "uint256"], [VOTER, 42, True, 1]).hex()
    assert _pid_and_voter({"data": data, "topics": [TOPIC["VoteCastAlpha"]]}, "VoteCastAlpha") == ("42", VOTER)
    d2 = "0x" + encode(["uint256", "uint8", "uint256", "string"], [42, 1, 1, ""]).hex()
    assert _pid_and_voter({"data": d2, "topics": [TOPIC["VoteCast"], _voter_topic(VOTER)]}, "VoteCast") == ("42", VOTER)


# --- outcome rules --------------------------------------------------------------
def test_quorum_basis_parsing():
    assert quorum_basis("oz", "support=bravo&quorum=for,abstain") == ("for", "abstain")
    assert quorum_basis("oz", "support=bravo&quorum=for,abstain&params=fractional") == ("for", "abstain")
    assert quorum_basis("oz", "support=approval&quorum=for") is None      # non-standard -> Tier B
    assert quorum_basis("bravo", None) == ("for",)
    assert quorum_basis("oz", "support=bravo&quorum=bravo") == ("for",)
    assert quorum_basis("oz", "support=bravo,fractional&quorum=for&params=fractional") == ("for",)
    assert quorum_basis("oz", "support=against,for&quorum=for&success=quorum") is None
    from hn.outcome import is_election
    assert is_election("support=for&params=account&counting=n-winners")
    assert not is_election("support=bravo&quorum=for,abstain")


def test_passes_and_mechanism():
    t = {"for": 50, "against": 10, "abstain": 0}
    assert passes(t, 40, ("for",), "bravo")
    t2 = {"for": 20, "against": 10, "abstain": 25}
    assert not passes(t2, 40, ("for",), "bravo")                 # Bravo: abstain does not count
    assert passes(t2, 40, ("for", "abstain"), "oz")              # OZ for+abstain
    assert flip_mechanism({"for": 20, "against": 10, "abstain": 0}, 40, ("for",)) == "quorum"
    assert flip_mechanism({"for": 50, "against": 60, "abstain": 0}, 40, ("for",)) == "majority"


# --- RPC chunking ---------------------------------------------------------------
def test_get_logs_halves_on_range_error(monkeypatch):
    rpc = Rpc("http://example.invalid")
    calls = []

    def fake_call(method, params):
        lo, hi = int(params[0]["fromBlock"], 16), int(params[0]["toBlock"], 16)
        calls.append((lo, hi))
        if hi - lo + 1 > 25:
            raise RpcError("-32005: query returned more than 10000 results")
        return []

    monkeypatch.setattr(rpc, "call", fake_call)
    chunks = list(rpc.get_logs(GOV, [TOPIC["VoteCast"]], 0, 99, chunk=100))
    covered = sorted((lo, hi) for lo, hi, _ in chunks)
    assert covered[0][0] == 0 and covered[-1][1] == 99
    assert all(b[0] == a[1] + 1 for a, b in zip(covered, covered[1:]))   # contiguous, no gaps


def test_gaps():
    assert validate._gaps([[0, 9], [10, 19]], 0, 19) == 0
    assert validate._gaps([[0, 9], [15, 19]], 0, 19) == 5
    assert validate._gaps([[0, 9]], 0, 19) == 10


# --- end-to-end validate on synthetic raw data ---------------------------------
def test_validate_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(validate, "ROOT", tmp_path)
    d = tmp_path / "data" / "interim" / "ethereum" / GOV
    d.mkdir(parents=True)
    (tmp_path / "data" / "processed").mkdir(parents=True)
    v2 = "0x" + "ee" * 20
    logs = [created(1), vote(1, 1, 30, VOTER, 1, "0x10"), vote(1, 0, 10, v2, 2, "0x11"),
            created(2), vote(2, 1, 5, VOTER, 3, "0x12")]
    logs.append(logs[1])                                 # duplicated raw line (resume artefact)
    with gzip.open(d / "logs.jsonl.gz", "wt") as fh:
        for lg in logs:
            fh.write(json.dumps(lg) + "\n")
    views = [
        {"proposal_id": "1", "state": "Executed", "tallies": {"for": "30", "against": "10", "abstain": "0"},
         "quorum": "25", "quorum_variants": {"quorumVotes()": "25"}, "created_block_ts": 1_600_000_000},
        {"proposal_id": "2", "state": "Defeated", "tallies": {"for": "5", "against": "0", "abstain": "0"},
         "quorum": "25", "quorum_variants": {"quorumVotes()": "25"}, "created_block_ts": 1_640_000_000},
    ]
    with gzip.open(d / "views.jsonl.gz", "wt") as fh:
        for v in views:
            fh.write(json.dumps(v) + "\n")
    (d / "manifest.json").write_text(json.dumps({
        "chain": "ethereum", "governor": GOV, "start_block": 0, "cutoff_block": 200,
        "ranges": [[0, 200]], "family": "bravo", "counting_mode": None, "token": "0x" + "11" * 20}))

    cfg = {"filters": {"min_decided": 2, "min_median_voters": 1, "min_span_days": 365}}
    validate.run(cfg)
    gv = __import__("pandas").read_csv(tmp_path / "data" / "processed" / "validation_governors.csv")
    row = gv.iloc[0]
    assert bool(row.votes_verified) and bool(row.outcome_verified) and row.quorum_getter == "quorumVotes()"
    daos = __import__("pandas").read_csv(tmp_path / "data" / "processed" / "daos_final.csv")
    assert daos.iloc[0].set == "A"


# --- HyperSync scan output -> select / collect --------------------------------
def _write_scan(root, chain, logs, ts):
    d = root / "data" / "raw" / "hypersync" / chain
    (d / "events").mkdir(parents=True)
    with gzip.open(d / "events" / "part-000000000000-000000000300.jsonl.gz", "wt") as fh:
        for lg in logs:
            fh.write(json.dumps(lg) + "\n")
    with gzip.open(d / "proposal_blocks.jsonl.gz", "wt") as fh:
        for b, t in ts.items():
            fh.write(json.dumps({"block": b, "timestamp": t}) + "\n")
    (d / "manifest.json").write_text(json.dumps({"chain": chain, "source": "test", "scan_height": 301,
                                                 "ranges": [[0, 301]], "n_logs": len(logs)}))


def test_to_rpc_shape_drops_empty_topics():
    from hn.hs import to_rpc_shape
    class L: pass
    lg = L(); lg.address = GOV; lg.topics = [TOPIC["VoteCast"], _voter_topic(VOTER), None, None]
    lg.data = "0x"; lg.block_number = 7; lg.transaction_hash = "0x01"; lg.log_index = 3
    r = to_rpc_shape(lg)
    assert r["topics"] == [TOPIC["VoteCast"], _voter_topic(VOTER)] and r["blockNumber"] == "0x7"


def test_select_summary_respects_cutoff(tmp_path, monkeypatch):
    from hn import hs, select
    monkeypatch.setattr(hs, "ROOT", tmp_path)
    p1, p2 = created(1), created(2)
    p1["blockNumber"], p2["blockNumber"] = hex(100), hex(200)
    logs = [p1, vote(1, 1, 5, VOTER, 1, "0x10"), p2, vote(2, 1, 5, VOTER, 2, "0x11")]
    _write_scan(tmp_path, "ethereum", logs, {100: 1_000, 200: 3_000})
    df = select.summarise_chain("ethereum", cutoff_ts=2_000, rpc=None)
    row = df[df.addr == GOV].iloc[0]
    assert row.n_created_std == 1            # proposal 2 created after the cutoff is excluded
    assert row.median_votes_per_proposal == 1


def test_collect_split_writes_complete_files(tmp_path, monkeypatch):
    from hn import hs, collect
    monkeypatch.setattr(hs, "ROOT", tmp_path)
    monkeypatch.setattr(collect, "ROOT", tmp_path)
    other = dict(created(9)); other["address"] = "0x" + "99" * 20
    _write_scan(tmp_path, "ethereum", [created(1), vote(1, 1, 5), other], {})
    collect._split("ethereum", {GOV})
    f = tmp_path / "data" / "interim" / "ethereum" / GOV / "logs.jsonl.gz"
    lines = gzip.open(f, "rt").read().splitlines()
    assert f.exists() and not f.with_suffix(".gz.part").exists() and len(lines) == 2


def test_indexed_id_variants_do_not_crash():
    from hn.select import _word0_or_topic1
    pid_topic = "0x" + format(77, "064x")
    lg = {"address": GOV, "topics": [TOPIC["ProposalExecuted"], pid_topic], "data": "0x",
          "blockNumber": "0x1", "transactionHash": "0x01", "logIndex": "0x0"}
    assert _word0_or_topic1(lg) == "77"
    assert decode_log(lg)["proposal_id"] == "77"
    bad_vote = {"address": GOV, "topics": [TOPIC["VoteCast"]], "data": "0x1234",
                "blockNumber": "0x1", "transactionHash": "0x02", "logIndex": "0x1"}
    assert decode_log(bad_vote)["event"] == "VoteCast_unparsed"


def test_select_counts_unparsed(tmp_path, monkeypatch):
    from hn import hs, select
    monkeypatch.setattr(hs, "ROOT", tmp_path)
    bad = {"address": GOV, "topics": [TOPIC["VoteCast"]], "data": "0x",
           "blockNumber": "0x5", "transactionHash": "0x03", "logIndex": "0x2"}
    p1 = created(1); p1["blockNumber"] = hex(100)
    _write_scan(tmp_path, "ethereum", [p1, bad], {100: 1_000})
    df = select.summarise_chain("ethereum", cutoff_ts=2_000, rpc=None)
    assert df[df.addr == GOV].iloc[0].n_unparsed == 1


def test_resolve_verify_matches_vote_weight():
    from hn import resolve
    class FakeRpc: pass
    rpc = FakeRpc()
    props = {"1": {"start_block": 50, "block": 40}}
    votes = [{"proposal_id": "1", "voter": VOTER, "weight": "30"}]
    resolve._votes_at = lambda r, tok, voter, block: 30 if block == 50 else 0
    assert resolve._verify(rpc, GOV, "0x" + "11" * 20, "bravo", props, votes) == (1, 1)
    resolve._votes_at = lambda r, tok, voter, block: 29
    assert resolve._verify(rpc, GOV, "0x" + "11" * 20, "bravo", props, votes) == (0, 1)
    assert resolve._addr_topic(VOTER) == _voter_topic(VOTER)


def test_detect_layout_finds_unique_positions():
    words = {"1": [1, 7, 0, 30, 10, 0, 99], "2": [2, 7, 0, 5, 0, 0, 99]}
    sums = {"1": {"for": 30, "against": 10, "abstain": 0}, "2": {"for": 5, "against": 0, "abstain": 0}}
    assert validate.detect_layout(["1", "2"], words, sums) == {"for": 3, "against": 4, "abstain": None}
    words["2"][4] = 3                                     # against no longer matches on proposal 2
    assert validate.detect_layout(["1", "2"], words, sums) is None


def test_outcome_rule_prefers_documented_getter_and_flags_ambiguity():
    tallies = {"1": {"for": 50, "against": 10, "abstain": 0}, "2": {"for": 20, "against": 5, "abstain": 0}}
    decided = [("1", "Executed"), ("2", "Defeated")]           # 2 fails quorum 40, not majority
    qv = {"1": {"quorum(snapshot)": 0, "quorum(proposalId)": 40}, "2": {"quorum(snapshot)": 0, "quorum(proposalId)": 40}}
    rule, getter, status = validate.find_outcome_rule("oz", "support=bravo&quorum=for,abstain", decided, qv, tallies)
    assert (rule, getter, status) == ("majority_and_quorum", "quorum(proposalId)", "verified")
    rule, getter, status = validate.find_outcome_rule(
        "oz", "support=against,for&quorum=for&success=majority",
        [("1", "Executed")], {"1": {"quorum(snapshot)": 40}}, tallies)
    assert status == "ambiguous"                                # both majority rules fit one proposal


def test_inspect_rpc_counts_without_topic_filter():
    from hn import hs

    class FakeRpc:
        def __init__(self):
            self.filters = []

        def block_number(self):
            return 10

        def get_logs(self, addr, topics0, start, end, chunk):
            assert topics0 is None and start == 3
            yield 3, 10, [{"topics": ["0xaa"]}, {"topics": ["0xaa"]}, {"topics": ["0xbb"]}]

    c = hs._inspect_rpc(FakeRpc(), "0xgov", 3)
    assert c["0xaa"] == 2 and c["0xbb"] == 1


# --- Amendment 4: Agora proposal variants ----------------------------------------
def test_decode_agora_variants():
    mod = "0x" + "99" * 20
    d = encode(["uint256", "address", "address[]", "uint256[]", "string[]", "bytes[]",
                "uint256", "uint256", "string", "uint8"], [5, VOTER, [VOTER], [0], [""], [b""], 10, 20, "t", 3])
    r = decode_log(_log(TOPIC["ProposalCreatedTyped"], d))
    assert r["event"] == "ProposalCreated" and r["variant"] == "standard" and r["proposal_type"] == 3
    d = encode(["uint256", "address", "address", "bytes", "uint256", "uint256", "string", "uint8"],
               [6, VOTER, mod, b"\x01", 11, 21, "m", 2])
    r = decode_log(_log(TOPIC["ProposalCreatedModuleTyped"], d))
    assert (r["variant"], r["voting_module"], r["proposal_type"], r["end_block"]) == ("module", mod, 2, 21)
    d = encode(["uint256", "address", "address", "bytes", "uint256", "uint256", "string"],
               [7, VOTER, mod, b"", 11, 21, "m"])
    r = decode_log(_log(TOPIC["ProposalCreatedModule"], d))
    assert r["variant"] == "module" and r["proposal_type"] is None and r["proposal_id"] == "7"


def test_type_threshold_rule():
    # type 1 needs 76%: 70% for -> defeated even with quorum; untyped proposal uses majority
    decided = [("1", "Defeated"), ("2", "Succeeded"), ("3", "Succeeded")]
    tallies = {"1": {"for": 70, "against": 30, "abstain": 0},
               "2": {"for": 80, "against": 20, "abstain": 0},
               "3": {"for": 51, "against": 49, "abstain": 0}}
    qv = {p: {"quorum(proposalId)": 10} for p in tallies}
    cm = "support=bravo&quorum=against,for,abstain&params=modules"
    rule, qg, st = validate.find_outcome_rule("oz", cm, decided, qv, tallies, {"1": 7600, "2": 7600})
    assert (rule, qg, st) == ("type_threshold_and_quorum", "quorum(proposalId)", "verified")
    rule, qg, st = validate.find_outcome_rule("oz", cm, decided, qv, tallies)      # without types: no fit
    assert st == "none"


def test_split_resplits_after_supplement(tmp_path, monkeypatch):
    from hn import hs, collect
    monkeypatch.setattr(hs, "ROOT", tmp_path)
    monkeypatch.setattr(collect, "ROOT", tmp_path)
    _write_scan(tmp_path, "ethereum", [created(1)], {100: 1_600_000_000})
    collect._split("ethereum", {GOV})
    lines = lambda: gzip.open(tmp_path / "data/interim/ethereum" / GOV / "logs.jsonl.gz", "rt").read().splitlines()
    assert len(lines()) == 1
    ex = tmp_path / "data/raw/hypersync/ethereum/events_extra"
    ex.mkdir()
    lg = created(2); lg["topics"][0] = TOPIC["ProposalCreatedTyped"]
    with gzip.open(ex / "part-000000000000-000000000301.jsonl.gz", "wt") as fh:
        fh.write(json.dumps(lg) + "\n")
    collect._split("ethereum", {GOV})
    assert len(lines()) == 2


# --- S0 / S1 -----------------------------------------------------------------------
def test_registry_offline(tmp_path, monkeypatch):
    import pandas as pd
    from hn import hs, registry
    monkeypatch.setattr(hs, "ROOT", tmp_path)
    monkeypatch.setattr(registry, "ROOT", tmp_path)
    monkeypatch.setattr(registry, "OUT", tmp_path / "results" / "registry")
    other = "0x" + "77" * 20
    v0 = vote(1, 1, 0, "0x" + "ee" * 20, 5, "0x13")           # zero weight
    logs = [created(1), vote(1, 1, 30, VOTER, 1, "0x10"), vote(1, 1, 5, VOTER, 2, "0x11"), v0,
            created(2), vote(2, 0, 7, VOTER, 3, "0x12")]
    lone = vote(9, 1, 3, VOTER, 4, "0x14"); lone["address"] = other  # votes, no ProposalCreated
    logs.append(lone)
    _write_scan(tmp_path, "ethereum", logs, {100: 1_600_000_000})
    P = tmp_path / "data" / "processed"; P.mkdir(parents=True)
    pd.DataFrame([{"chain": "ethereum", "addr": GOV, "n_created_std": 2, "n_executed": 0, "n_canceled": 0,
                   "n_votes": 5, "n_unparsed": 0, "median_votes_per_proposal": 2.0, "first_ts": 1.6e9,
                   "last_ts": 1.6e9},
                  {"chain": "ethereum", "addr": other, "n_created_std": 0, "n_executed": 0, "n_canceled": 0,
                   "n_votes": 1, "n_unparsed": 0, "median_votes_per_proposal": 0.0, "first_ts": None,
                   "last_ts": None}]).to_parquet(P / "frame_ethereum.parquet")
    (P / "dao_candidates.json").write_text(json.dumps([{"dao_id": "ethereum:0x11", "chain": "ethereum",
        "token": "0x11", "governors": [GOV], "families": ["bravo"], "n_created_std": 2, "n_executed": 0,
        "first_ts": 1.6e9, "last_ts": 1.6e9, "median_votes_main": 2.0, "passes_prefilters": False}]))
    cfg = {"cutoff_utc": "2026-11-01T00:00:00",
           "filters": {"min_decided": 20, "min_median_voters": 10, "min_span_days": 365,
                       "light_min_created_per_governor": 1}}
    registry.run(cfg, ["ethereum"])
    reg = pd.read_csv(tmp_path / "results" / "registry" / "governor_registry.csv").set_index("address")
    g = reg.loc[GOV]
    assert g.v2_n_zero_weight_votes == 1 and g.v2_n_repeated_voter_proposal_pairs == 1
    assert g.v2_n_created_before_cutoff == 2 and g.v2_median_nonzero_voters_per_proposal == 1
    assert g.v1_stage == "group_prefilter" and "executed<1" in g.v1_exclusion_reason
    assert g.vp_source_status == "candidate_getter" and g.authority_status == "not_checked"
    assert reg.loc[other].identification_status == "mechanism_unrecognized"
    assert not reg.identification_status.str.contains("verified").any()


def test_baseline_freeze_and_verify(tmp_path, monkeypatch, capsys):
    from hn import baseline
    monkeypatch.setattr(baseline, "ROOT", tmp_path)
    monkeypatch.setattr(baseline, "OUT", tmp_path / "results" / "baseline_v1")
    monkeypatch.setattr(baseline, "SNAP", tmp_path / "data" / "baselines" / "v1")
    (tmp_path / "data" / "processed").mkdir(parents=True)
    (tmp_path / "data" / "processed" / "x.csv").write_text("a\n1\n")
    (tmp_path / "config.yaml").write_text("x: 1\n")
    baseline.run()
    assert (tmp_path / "data" / "baselines" / "v1" / "data" / "processed" / "x.csv").exists()
    with pytest.raises(SystemExit):
        baseline.run()                                   # never overwrite a frozen baseline
    (tmp_path / "data" / "processed" / "x.csv").write_text("a\n2\n")
    baseline.run(verify=True)
    assert "changed 1" in capsys.readouterr().out
