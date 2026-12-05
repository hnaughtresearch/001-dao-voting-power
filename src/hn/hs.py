"""Step 1 · Full-chain scan of governor events with Envio HyperSync (free tier, no card).

Writes raw pages exactly as received (converted to the eth_getLogs JSON shape):
  data/raw/hypersync/<chain>/events/part-<from>-<to>.jsonl.gz   all governor-family logs
  data/raw/hypersync/<chain>/proposal_blocks.jsonl.gz           block number -> timestamp for
                                                                every ProposalCreated block
  data/raw/hypersync/<chain>/manifest.json                      covered ranges, counts, hashes
The scan runs to the HyperSync height at scan time (not to the cutoff) so that stored on-chain
tallies, read later at the latest block, include every vote. The study cutoff is applied to
proposal creation time in `select`. Resumable: re-running continues from the last page.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import gzip
import hashlib
import json
import os
from pathlib import Path

from .constants import ALL_TOPICS, CREATED_TOPICS, EXTRA_TOPICS, TOPIC

ROOT = Path(__file__).resolve().parents[2]


def _hs():
    import hypersync  # imported lazily: only the scan needs it
    return hypersync


def to_rpc_shape(lg) -> dict:
    """HyperSync Log -> the eth_getLogs dict shape that hn.decode expects."""
    topics = [t for t in (lg.topics or []) if t]
    return {"address": lg.address, "topics": topics, "data": lg.data or "0x",
            "blockNumber": hex(lg.block_number), "transactionHash": lg.transaction_hash,
            "logIndex": hex(lg.log_index)}


def _int(x) -> int:
    if isinstance(x, int):
        return x
    return int(x, 16) if str(x).startswith("0x") else int(x)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def chain_dir(chain: str) -> Path:
    return ROOT / "data" / "raw" / "hypersync" / chain


def _client(url: str, token: str):
    hs = _hs()
    return hs.HypersyncClient(hs.ClientConfig(url=url, api_token=token, max_num_retries=12,
                                              proactive_rate_limit_sleep=True))


async def _scan_events(chain: str, url: str, token: str) -> None:
    hs = _hs()
    d = chain_dir(chain)
    (d / "events").mkdir(parents=True, exist_ok=True)
    man_p = d / "manifest.json"
    man = json.loads(man_p.read_text()) if man_p.exists() else {
        "chain": chain, "source": url, "topics": ALL_TOPICS, "ranges": [], "n_logs": 0, "files": {}}
    c = _client(url, token)
    height = await c.get_height()
    if "scan_height" not in man:
        man["scan_height"] = height          # frozen at the first run; resumes go to the same height
    end = man["scan_height"]
    cur = man["ranges"][-1][1] if man["ranges"] else 0
    fields = hs.FieldSelection(log=[hs.LogField.ADDRESS, hs.LogField.DATA, hs.LogField.TOPIC0,
                                    hs.LogField.TOPIC1, hs.LogField.TOPIC2, hs.LogField.TOPIC3,
                                    hs.LogField.BLOCK_NUMBER, hs.LogField.TRANSACTION_HASH,
                                    hs.LogField.LOG_INDEX])
    while cur < end:
        q = hs.Query(from_block=cur, to_block=end, field_selection=fields,
                     logs=[hs.LogSelection(topics=[ALL_TOPICS])])
        r = await c.get(q)
        nxt = min(r.next_block, end)
        if nxt <= cur:
            raise SystemExit(f"[{chain}] HyperSync returned no progress at block {cur}")
        name = f"part-{cur:012d}-{nxt:012d}.jsonl.gz"
        path = d / "events" / name
        with gzip.open(path, "wt") as fh:
            for lg in r.data.logs:
                fh.write(json.dumps(to_rpc_shape(lg)) + "\n")
        man["ranges"].append([cur, nxt])                 # half-open [cur, nxt)
        man["n_logs"] += len(r.data.logs)
        man["files"][name] = _sha256(path)
        man_p.write_text(json.dumps(man))                # checkpoint after every page
        print(f"  [{chain}] blocks {cur:,}–{nxt:,} of {end:,}: +{len(r.data.logs)} logs "
              f"(total {man['n_logs']:,})", end="\r")
        cur = nxt
    print()

    # ProposalCreated block timestamps (small second pass; blocks are joined to returned logs).
    bp = d / "proposal_blocks.jsonl.gz"
    if not man.get("proposal_blocks_done"):
        cur, n = 0, 0
        bfields = hs.FieldSelection(log=[hs.LogField.BLOCK_NUMBER],
                                    block=[hs.BlockField.NUMBER, hs.BlockField.TIMESTAMP])
        with gzip.open(bp, "wt") as fh:
            while cur < end:
                q = hs.Query(from_block=cur, to_block=end, field_selection=bfields,
                             logs=[hs.LogSelection(topics=[CREATED_TOPICS])])
                r = await c.get(q)
                for b in r.data.blocks:
                    fh.write(json.dumps({"block": _int(b.number), "timestamp": _int(b.timestamp)}) + "\n")
                    n += 1
                if r.next_block <= cur:
                    break
                cur = min(r.next_block, end)
        man.update(proposal_blocks_done=True, n_proposal_blocks=n, proposal_blocks_sha256=_sha256(bp))
    man["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    man_p.write_text(json.dumps(man, indent=1))
    print(f"[{chain}] done: {man['n_logs']:,} logs, {man.get('n_proposal_blocks', 0):,} proposal blocks")


async def _scan_extra(chain: str, url: str, token: str) -> None:
    """Supplement for chains scanned before Amendment 4: the extra ProposalCreated variants over
    exactly the same block range [0, scan_height) as the main scan, with block timestamps joined."""
    hs = _hs()
    d = chain_dir(chain)
    main = json.loads((d / "manifest.json").read_text())
    end = main["scan_height"]
    (d / "events_extra").mkdir(parents=True, exist_ok=True)
    man_p = d / "manifest_extra.json"
    man = json.loads(man_p.read_text()) if man_p.exists() else {
        "chain": chain, "source": url, "topics": EXTRA_TOPICS, "scan_height": end,
        "ranges": [], "n_logs": 0, "files": {}}
    if man["scan_height"] != end:
        raise SystemExit(f"[{chain}] supplement height {man['scan_height']} != main scan height {end}")
    if man.get("finished_utc"):
        print(f"[{chain}] supplement already complete: {man['n_logs']} logs")
        return
    c = _client(url, token)
    cur = man["ranges"][-1][1] if man["ranges"] else 0
    fields = hs.FieldSelection(log=[hs.LogField.ADDRESS, hs.LogField.DATA, hs.LogField.TOPIC0,
                                    hs.LogField.TOPIC1, hs.LogField.TOPIC2, hs.LogField.TOPIC3,
                                    hs.LogField.BLOCK_NUMBER, hs.LogField.TRANSACTION_HASH,
                                    hs.LogField.LOG_INDEX],
                               block=[hs.BlockField.NUMBER, hs.BlockField.TIMESTAMP])
    bp = d / "proposal_blocks_extra.jsonl.gz"
    while cur < end:
        r = await c.get(hs.Query(from_block=cur, to_block=end, field_selection=fields,
                                 logs=[hs.LogSelection(topics=[EXTRA_TOPICS])]))
        nxt = min(r.next_block, end)
        if nxt <= cur:
            raise SystemExit(f"[{chain}] HyperSync returned no progress at block {cur}")
        name = f"part-{cur:012d}-{nxt:012d}.jsonl.gz"
        path = d / "events_extra" / name
        with gzip.open(path, "wt") as fh:
            for lg in r.data.logs:
                fh.write(json.dumps(to_rpc_shape(lg)) + "\n")
        with gzip.open(bp, "at") as fh:
            for b in r.data.blocks:
                fh.write(json.dumps({"block": _int(b.number), "timestamp": _int(b.timestamp)}) + "\n")
        man["ranges"].append([cur, nxt])
        man["n_logs"] += len(r.data.logs)
        man["files"][name] = _sha256(path)
        man_p.write_text(json.dumps(man))
        print(f"  [{chain}] supplement blocks {cur:,}–{nxt:,} of {end:,}: total {man['n_logs']:,} logs", end="\r")
        cur = nxt
    print()
    man["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    man["proposal_blocks_extra_sha256"] = _sha256(bp) if bp.exists() else None
    man_p.write_text(json.dumps(man, indent=1))
    print(f"[{chain}] supplement done: {man['n_logs']:,} logs")


def needs_extra(chain: str) -> bool:
    """True if the main scan of this chain predates the extra topics."""
    p = chain_dir(chain) / "manifest.json"
    if not p.exists():
        return False
    return not set(EXTRA_TOPICS) <= set(json.loads(p.read_text()).get("topics", []))


def run(cfg: dict, chains: list[str]) -> None:
    token = os.environ.get("HYPERSYNC_TOKEN")
    if not token:
        raise SystemExit("set HYPERSYNC_TOKEN (free token from envio.dev)")
    for ch in chains:
        print(f"== scan {ch}")
        url = cfg["chains"][ch]["hypersync_url"]
        asyncio.run(_scan_events(ch, url, token))
        if needs_extra(ch):
            asyncio.run(_scan_extra(ch, url, token))


# --- discovery: which events does a contract actually emit? -------------------------------------
CANDIDATE_SIGNATURES = [
    "ProposalCreated(uint256,address,address[],uint256[],string[],bytes[],uint256,uint256,string)",
    "ProposalCreated(uint256,address,address[],uint256[],string[],bytes[],uint256,uint256,string,uint8)",
    "ProposalCreated(uint256,address,address,bytes,uint256,uint256,string)",
    "ProposalCreated(uint256,address,address,bytes,uint256,uint256,string,uint8)",
    "VoteCast(address,uint256,uint8,uint256,string)",
    "VoteCastWithParams(address,uint256,uint8,uint256,string,bytes)",
    "VoteCast(address,uint256,bool,uint256)",
    "ProposalExecuted(uint256)", "ProposalCanceled(uint256)", "ProposalQueued(uint256,uint256)",
    "ProposalDeadlineUpdated(uint256,uint64)", "ProposalTypeUpdated(uint256,uint8)",
    "ProposalTypeSet(uint8,uint16,uint16,string)", "ProposalTypeSet(uint256,uint16,uint16,string)",
    "QuorumNumeratorUpdated(uint256,uint256)", "Upgraded(address)", "AdminChanged(address,address)",
    "Initialized(uint8)", "Initialized(uint64)", "ManagerSet(address,address)",
    "VotingDelaySet(uint256,uint256)", "VotingPeriodSet(uint256,uint256)",
    "ProposalThresholdSet(uint256,uint256)", "TimelockChange(address,address)",
]


def _first_known_block(chain: str, addr: str) -> int:
    """Earliest block of this contract's logs already on disk (interim split or raw scan); 0 if none."""
    best = None
    f = ROOT / "data" / "interim" / chain / addr / "logs.jsonl.gz"
    files = [f] if f.exists() else sorted((chain_dir(chain) / "events").glob("part-*.jsonl.gz"))
    for fp in files:
        with gzip.open(fp, "rt", encoding="utf-8") as fh:
            for line in fh:
                lg = json.loads(line)
                if lg.get("address", "").lower() == addr:
                    b = _int(lg.get("blockNumber"))
                    best = b if best is None else min(best, b)
        if best is not None and fp == f:
            break
    return best or 0


async def _inspect(url: str, token: str, addr: str, start: int):
    from collections import Counter
    hs = _hs()
    c = hs.HypersyncClient(hs.ClientConfig(url=url, api_token=token, max_num_retries=6,
                                           http_req_timeout_millis=180_000,
                                           proactive_rate_limit_sleep=True))
    end = await c.get_height()
    counts, cur = Counter(), start
    sel = hs.LogSelection(address=[addr])
    fields = hs.FieldSelection(log=[hs.LogField.TOPIC0])
    while cur < end:
        r = await c.get(hs.Query(from_block=cur, to_block=end, logs=[sel], field_selection=fields))
        for lg in r.data.logs:
            counts[(lg.topics or [None])[0]] += 1
        if r.next_block <= cur:
            break
        cur = min(r.next_block, end)
        print(f"  ... block {cur:,} / {end:,}, {sum(counts.values()):,} logs", flush=True)
    return counts


def _inspect_rpc(rpc, addr: str, start: int):
    from collections import Counter
    counts = Counter()
    end = rpc.block_number()
    for lo, hi, logs in rpc.get_logs(addr, None, start, end, chunk=2_000_000):
        for lg in logs:
            counts[(lg.get("topics") or [None])[0]] += 1
        print(f"  ... block {hi:,} / {end:,}, {sum(counts.values()):,} logs", flush=True)
    return counts


def inspect(cfg: dict, chain: str, addrs: list[str], source: str = "hypersync",
            rpc=None, from_block: int | None = None) -> None:
    from eth_hash.auto import keccak
    known = {"0x" + keccak(s.encode()).hex(): s for s in CANDIDATE_SIGNATURES}
    for a in addrs:
        a = a.lower()
        start = from_block if from_block is not None else _first_known_block(chain, a)
        print(f"\n== {chain} {a}: scanning from block {start:,} via {source}", flush=True)
        if source == "rpc":
            counts = _inspect_rpc(rpc, a, start)
        else:
            token = os.environ.get("HYPERSYNC_TOKEN")
            if not token:
                raise SystemExit("set HYPERSYNC_TOKEN")
            counts = asyncio.run(_inspect(cfg["chains"][chain]["hypersync_url"], token, a, start))
        print(f"== {sum(counts.values())} logs, {len(counts)} distinct events")
        for t0, n in counts.most_common():
            print(f"  {n:>9,}  {t0}  {known.get(t0, '?? unknown signature')}")
